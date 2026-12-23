/* A minimal WebSocket client (online_ws.h). */
#include "online_ws.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <bcrypt.h>
typedef SOCKET ows_sock;
#define OWS_BAD INVALID_SOCKET
#define ows_closesock closesocket
#define OWS_WOULDBLOCK(e) ((e) == WSAEWOULDBLOCK || (e) == WSAEINPROGRESS)
static int ows_errno(void) { return WSAGetLastError(); }
#ifdef _MSC_VER
#define strncasecmp _strnicmp
#endif
#else
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <netdb.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <strings.h>
typedef int ows_sock;
#define OWS_BAD (-1)
#define ows_closesock close
#define OWS_WOULDBLOCK(e) ((e) == EINPROGRESS || (e) == EWOULDBLOCK || (e) == EAGAIN)
static int ows_errno(void) { return errno; }
#endif
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0   /* macOS: SO_NOSIGPIPE on the socket instead; Windows has no SIGPIPE */
#endif

#ifdef HORIZON_ONLINE_TLS
#include <mbedtls/ssl.h>
#include <mbedtls/entropy.h>
#include <mbedtls/ctr_drbg.h>
#include <mbedtls/x509_crt.h>
#include <mbedtls/error.h>
#include <mbedtls/net_sockets.h>   /* only its error codes: the sockets are ours */
#if defined(MBEDTLS_PSA_CRYPTO_C)
#include <psa/crypto.h>
#endif
#include "online_roots.h"
#endif

struct OwsConn {
  ows_sock s;
  int tls, closed, sent_close;
#ifdef HORIZON_ONLINE_TLS
  mbedtls_ssl_context ssl;
  mbedtls_ssl_config conf;
  mbedtls_ctr_drbg_context drbg;
  mbedtls_entropy_context ent;
  mbedtls_x509_crt ca;
#endif
  uint8_t *rbuf; size_t rlen, rcap;          /* bytes read, not yet parsed */
  uint8_t *msg; size_t mlen; int in_msg, msg_bin, want_text;   /* a fragmented message being put together */
  uint64_t heard;                             /* when the last frame of any kind came (pongs too) */
};

/* ---- clock, random ---- */
uint64_t ows_now_ms(void) {
#ifdef _WIN32
  return GetTickCount64();
#else
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
#endif
}

int ows_random(void *buf, size_t n) {
#ifdef _WIN32
  return BCryptGenRandom(NULL, buf, (ULONG)n, BCRYPT_USE_SYSTEM_PREFERRED_RNG) == 0 ? 0 : -1;
#elif defined(__APPLE__)
  arc4random_buf(buf, n); return 0;
#else
  FILE *f = fopen("/dev/urandom", "rb");
  if (!f) return -1;
  size_t got = fread(buf, 1, n, f); fclose(f);
  return got == n ? 0 : -1;
#endif
}

int ows_has_tls(void) {
#ifdef HORIZON_ONLINE_TLS
  return 1;
#else
  return 0;
#endif
}

static void ows_net_init(void) {
#ifdef _WIN32
  static int done; if (!done) { WSADATA w; WSAStartup(MAKEWORD(2, 2), &w); done = 1; }
#endif
}

/* ---- SHA-1 and base64, for the handshake's key check ---- */
typedef struct { uint32_t h[5]; uint64_t n; uint8_t b[64]; } Sha1;
#define ROL(x, k) (((x) << (k)) | ((x) >> (32 - (k))))
static void sha1_block(Sha1 *s, const uint8_t *p) {
  uint32_t w[80], a = s->h[0], b = s->h[1], c = s->h[2], d = s->h[3], e = s->h[4];
  for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4 * i] << 24 | (uint32_t)p[4 * i + 1] << 16 | (uint32_t)p[4 * i + 2] << 8 | p[4 * i + 3];
  for (int i = 16; i < 80; i++) w[i] = ROL(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
  for (int i = 0; i < 80; i++) {
    uint32_t f, k;
    if (i < 20) { f = (b & c) | (~b & d); k = 0x5A827999; }
    else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1; }
    else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDC; }
    else { f = b ^ c ^ d; k = 0xCA62C1D6; }
    uint32_t t = ROL(a, 5) + f + e + k + w[i]; e = d; d = c; c = ROL(b, 30); b = a; a = t;
  }
  s->h[0] += a; s->h[1] += b; s->h[2] += c; s->h[3] += d; s->h[4] += e;
}
static void sha1(const uint8_t *p, size_t n, uint8_t out[20]) {
  Sha1 s = {{0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0}, 0, {0}};
  size_t i = 0;
  for (; i + 64 <= n; i += 64) sha1_block(&s, p + i);
  uint8_t t[128] = {0}; size_t r = n - i; memcpy(t, p + i, r); t[r] = 0x80;
  size_t tl = r + 1 + 8 <= 64 ? 64 : 128; uint64_t bits = (uint64_t)n * 8;
  for (int k = 0; k < 8; k++) t[tl - 1 - k] = (uint8_t)(bits >> (8 * k));
  sha1_block(&s, t); if (tl == 128) sha1_block(&s, t + 64);
  for (int k = 0; k < 5; k++) { out[4 * k] = s.h[k] >> 24; out[4 * k + 1] = s.h[k] >> 16; out[4 * k + 2] = s.h[k] >> 8; out[4 * k + 3] = s.h[k]; }
}
static void b64(const uint8_t *p, size_t n, char *out) {
  static const char a[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  size_t o = 0;
  for (size_t i = 0; i < n; i += 3) {
    uint32_t v = (uint32_t)p[i] << 16 | (i + 1 < n ? (uint32_t)p[i + 1] << 8 : 0) | (i + 2 < n ? p[i + 2] : 0);
    out[o++] = a[v >> 18 & 63]; out[o++] = a[v >> 12 & 63];
    out[o++] = i + 1 < n ? a[v >> 6 & 63] : '='; out[o++] = i + 2 < n ? a[v & 63] : '=';
  }
  out[o] = 0;
}

/* ---- raw I/O: plain or TLS ---- */
/* waits until the socket is readable (1), the time is up (0) or an error (-1) */
static int wait_readable(ows_sock s, int ms) {
  fd_set r; FD_ZERO(&r); FD_SET(s, &r);
  struct timeval tv = { ms / 1000, (ms % 1000) * 1000 };
  int n = select((int)s + 1, &r, NULL, NULL, &tv);
  return n < 0 ? -1 : n > 0;
}

static int sock_send_all(ows_sock s, const uint8_t *p, size_t n) {
  while (n > 0) {
    int k = (int)send(s, (const char *)p, (int)(n > 0x40000000 ? 0x40000000 : n), MSG_NOSIGNAL);
    if (k <= 0) return -1;   /* the socket's send timeout (SO_SNDTIMEO) bounds the wait */
    p += k; n -= (size_t)k;
  }
  return 0;
}

#ifdef HORIZON_ONLINE_TLS
static int bio_send(void *ctx, const unsigned char *p, size_t n) {
  OwsConn *c = ctx;
  int k = (int)send(c->s, (const char *)p, (int)n, MSG_NOSIGNAL);
  if (k < 0) return OWS_WOULDBLOCK(ows_errno()) ? MBEDTLS_ERR_SSL_WANT_WRITE : MBEDTLS_ERR_NET_SEND_FAILED;
  return k;
}
static int bio_recv_timeout(void *ctx, unsigned char *p, size_t n, uint32_t ms) {
  OwsConn *c = ctx;
  int w = wait_readable(c->s, (int)ms);
  if (w == 0) return MBEDTLS_ERR_SSL_TIMEOUT;
  if (w < 0) return MBEDTLS_ERR_NET_RECV_FAILED;
  int k = (int)recv(c->s, (char *)p, (int)n, 0);
  if (k == 0) return MBEDTLS_ERR_NET_CONN_RESET;
  if (k < 0) return OWS_WOULDBLOCK(ows_errno()) ? MBEDTLS_ERR_SSL_WANT_READ : MBEDTLS_ERR_NET_RECV_FAILED;
  return k;
}
#endif

static int io_write(OwsConn *c, const uint8_t *p, size_t n) {
#ifdef HORIZON_ONLINE_TLS
  if (c->tls) {
    while (n > 0) {
      int k = mbedtls_ssl_write(&c->ssl, p, n);
      if (k == MBEDTLS_ERR_SSL_WANT_READ || k == MBEDTLS_ERR_SSL_WANT_WRITE) continue;
      if (k <= 0) return -1;
      p += k; n -= (size_t)k;
    }
    return 0;
  }
#endif
  return sock_send_all(c->s, p, n);
}

/* reads what is there (up to n), waiting at most ms: bytes read, 0 if the time is up, -1 at an error or the end */
static int io_read(OwsConn *c, uint8_t *p, size_t n, int ms) {
#ifdef HORIZON_ONLINE_TLS
  if (c->tls) {
    mbedtls_ssl_conf_read_timeout(&c->conf, (uint32_t)(ms > 0 ? ms : 1));
    for (;;) {
      int k = mbedtls_ssl_read(&c->ssl, p, n);
      if (k > 0) return k;
      if (k == MBEDTLS_ERR_SSL_TIMEOUT || k == MBEDTLS_ERR_SSL_WANT_READ) return 0;
#ifdef MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET
      if (k == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET) continue;   /* TLS 1.3: a ticket, not data */
#endif
      if (k == MBEDTLS_ERR_SSL_WANT_WRITE) continue;
      return -1;
    }
  }
#endif
  int w = wait_readable(c->s, ms);
  if (w <= 0) return w;
  int k = (int)recv(c->s, (char *)p, (int)n, 0);
  if (k > 0) return k;
  if (k < 0 && OWS_WOULDBLOCK(ows_errno())) return 0;
  return -1;
}

/* ---- connect ---- */
static int parse_url(const char *url, int *tls, char *host, size_t hn, char *port, size_t pn, char *path, size_t pathn) {
  const char *p;
  if (!strncmp(url, "ws://", 5)) { *tls = 0; p = url + 5; }
  else if (!strncmp(url, "wss://", 6)) { *tls = 1; p = url + 6; }
  else if (!strncmp(url, "http://", 7)) { *tls = 0; p = url + 7; }
  else if (!strncmp(url, "https://", 8)) { *tls = 1; p = url + 8; }
  else return -1;
  const char *slash = strchr(p, '/'), *end = slash ? slash : p + strlen(p);
  const char *colon = NULL;
  if (*p == '[') {   /* [v6]:port */
    const char *rb = memchr(p, ']', (size_t)(end - p)); if (!rb) return -1;
    if ((size_t)(rb - p - 1) >= hn) return -1;
    memcpy(host, p + 1, (size_t)(rb - p - 1)); host[rb - p - 1] = 0;
    colon = rb + 1 < end && rb[1] == ':' ? rb + 1 : NULL;
  } else {
    colon = memchr(p, ':', (size_t)(end - p));
    const char *he = colon ? colon : end;
    if (he == p || (size_t)(he - p) >= hn) return -1;
    memcpy(host, p, (size_t)(he - p)); host[he - p] = 0;
  }
  if (colon) { if ((size_t)(end - colon - 1) >= pn || end == colon + 1) return -1; memcpy(port, colon + 1, (size_t)(end - colon - 1)); port[end - colon - 1] = 0; }
  else snprintf(port, pn, "%s", *tls ? "443" : "80");
  snprintf(path, pathn, "%s", slash ? slash : "/");
  return 0;
}

static void set_timeouts(ows_sock s, int ms) {
#ifdef _WIN32
  DWORD t = (DWORD)ms; setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (const char *)&t, sizeof t);
#else
  struct timeval tv = { ms / 1000, (ms % 1000) * 1000 }; setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
#endif
}

static void set_blocking(ows_sock s, int on) {
#ifdef _WIN32
  u_long nb = on ? 0 : 1; ioctlsocket(s, FIONBIO, &nb);
#else
  int fl = fcntl(s, F_GETFL, 0); fcntl(s, F_SETFL, on ? (fl & ~O_NONBLOCK) : (fl | O_NONBLOCK));
#endif
}

static ows_sock tcp_connect(const char *host, const char *port, int timeout_ms, char *err, size_t errn) {
  struct addrinfo hints, *res = NULL, *ai;
  memset(&hints, 0, sizeof hints); hints.ai_family = AF_UNSPEC; hints.ai_socktype = SOCK_STREAM;
  int rc = getaddrinfo(host, port, &hints, &res);
  if (rc != 0 || !res) { snprintf(err, errn, "cannot resolve the server's name"); return OWS_BAD; }
  ows_sock s = OWS_BAD;
  for (ai = res; ai; ai = ai->ai_next) {
    s = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
    if (s == OWS_BAD) continue;
#ifdef SO_NOSIGPIPE
    { int one = 1; setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one); }
#endif
    set_blocking(s, 0);
    int ok = connect(s, ai->ai_addr, (int)ai->ai_addrlen) == 0;
    if (!ok && OWS_WOULDBLOCK(ows_errno())) {
      fd_set w; FD_ZERO(&w); FD_SET(s, &w);
      fd_set e; FD_ZERO(&e); FD_SET(s, &e);
      struct timeval tv = { timeout_ms / 1000, (timeout_ms % 1000) * 1000 };
      if (select((int)s + 1, NULL, &w, &e, &tv) > 0 && FD_ISSET(s, &w)) {
        int so = 0; socklen_t sl = sizeof so;
        getsockopt(s, SOL_SOCKET, SO_ERROR, (char *)&so, &sl);
        ok = so == 0;
      }
    }
    if (ok) break;
    ows_closesock(s); s = OWS_BAD;
  }
  freeaddrinfo(res);
  if (s == OWS_BAD) { snprintf(err, errn, "cannot connect to the server"); return OWS_BAD; }
  set_blocking(s, 1);
  set_timeouts(s, 10000);
  int one = 1; setsockopt(s, IPPROTO_TCP, TCP_NODELAY, (const char *)&one, sizeof one);   /* small frames, sent now */
  return s;
}

#ifdef HORIZON_ONLINE_TLS
static int tls_start(OwsConn *c, const char *host, const char *ca_file, int timeout_ms, char *err, size_t errn) {
  int rc;
#if defined(MBEDTLS_PSA_CRYPTO_C)
  psa_crypto_init();   /* TLS 1.3 needs it (idempotent) */
#endif
  mbedtls_ssl_init(&c->ssl); mbedtls_ssl_config_init(&c->conf); mbedtls_ctr_drbg_init(&c->drbg);
  mbedtls_entropy_init(&c->ent); mbedtls_x509_crt_init(&c->ca);
  c->tls = 1;
  if ((rc = mbedtls_ctr_drbg_seed(&c->drbg, mbedtls_entropy_func, &c->ent, (const unsigned char *)"horizon", 7)) != 0) goto fail;
  if (ca_file && *ca_file) {
    if ((rc = mbedtls_x509_crt_parse_file(&c->ca, ca_file)) < 0) { snprintf(err, errn, "cannot read the CA file"); return -1; }
  } else {
    for (size_t i = 0; i < sizeof online_roots / sizeof online_roots[0]; i++)
      mbedtls_x509_crt_parse(&c->ca, (const unsigned char *)online_roots[i], strlen(online_roots[i]) + 1);
  }
  if ((rc = mbedtls_ssl_config_defaults(&c->conf, MBEDTLS_SSL_IS_CLIENT, MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT)) != 0) goto fail;
  mbedtls_ssl_conf_authmode(&c->conf, MBEDTLS_SSL_VERIFY_REQUIRED);
  mbedtls_ssl_conf_ca_chain(&c->conf, &c->ca, NULL);
  mbedtls_ssl_conf_rng(&c->conf, mbedtls_ctr_drbg_random, &c->drbg);
  mbedtls_ssl_conf_read_timeout(&c->conf, (uint32_t)timeout_ms);
  if ((rc = mbedtls_ssl_setup(&c->ssl, &c->conf)) != 0) goto fail;
  if ((rc = mbedtls_ssl_set_hostname(&c->ssl, host)) != 0) goto fail;
  mbedtls_ssl_set_bio(&c->ssl, c, bio_send, NULL, bio_recv_timeout);
  while ((rc = mbedtls_ssl_handshake(&c->ssl)) != 0) {
    if (rc != MBEDTLS_ERR_SSL_WANT_READ && rc != MBEDTLS_ERR_SSL_WANT_WRITE) goto fail;
  }
  return 0;
fail:;
  char e[120]; mbedtls_strerror(rc, e, sizeof e);
  uint32_t v = mbedtls_ssl_get_verify_result(&c->ssl);
  if (v != 0 && v != (uint32_t)-1) snprintf(err, errn, "TLS: the server's certificate is not trusted (%s)", e);
  else snprintf(err, errn, "TLS: %s", e);
  return -1;
}
#endif

static void conn_free(OwsConn *c) {
  if (!c) return;
#ifdef HORIZON_ONLINE_TLS
  if (c->tls) {
    mbedtls_ssl_free(&c->ssl); mbedtls_ssl_config_free(&c->conf); mbedtls_ctr_drbg_free(&c->drbg);
    mbedtls_entropy_free(&c->ent); mbedtls_x509_crt_free(&c->ca);
  }
#endif
  if (c->s != OWS_BAD) ows_closesock(c->s);
  free(c->rbuf); free(c->msg); free(c);
}

static int has_token(const char *hdrs, const char *name, const char *want, int exact) {
  /* a header (case-insensitive name) whose value equals (exact) or contains a token equal to `want` (case-insensitive) */
  size_t nl = strlen(name);
  for (const char *l = hdrs; l && *l; l = strstr(l, "\r\n") ? strstr(l, "\r\n") + 2 : NULL) {
    if (strncasecmp(l, name, nl) || l[nl] != ':') continue;
    const char *v = l + nl + 1; while (*v == ' ' || *v == '\t') v++;
    const char *e = strstr(v, "\r\n"); size_t vl = e ? (size_t)(e - v) : strlen(v);
    while (vl && (v[vl - 1] == ' ' || v[vl - 1] == '\t')) vl--;
    if (exact) return strlen(want) == vl && !strncmp(v, want, vl);
    for (size_t i = 0; i + strlen(want) <= vl; i++)
      if (!strncasecmp(v + i, want, strlen(want))) return 1;
  }
  return 0;
}

OwsConn *ows_connect(const char *url, const char *ca_file, int timeout_ms, char *err, size_t errn) {
  char host[256], port[16], path[512]; int tls;
  char dummy[8]; if (!err || !errn) { err = dummy; errn = sizeof dummy; }
  err[0] = 0;
  if (parse_url(url, &tls, host, sizeof host, port, sizeof port, path, sizeof path)) { snprintf(err, errn, "bad server address"); return NULL; }
#ifndef HORIZON_ONLINE_TLS
  if (tls) { snprintf(err, errn, "this build has no TLS (wss://)"); return NULL; }
#endif
  ows_net_init();
  OwsConn *c = calloc(1, sizeof *c);
  if (!c) return NULL;
  c->s = OWS_BAD; c->rcap = 8192; c->rbuf = malloc(c->rcap);
  if (!c->rbuf) { conn_free(c); return NULL; }
  uint64_t t0 = ows_now_ms();
  c->s = tcp_connect(host, port, timeout_ms, err, errn);
  if (c->s == OWS_BAD) { conn_free(c); return NULL; }
#ifdef HORIZON_ONLINE_TLS
  if (tls && tls_start(c, host, ca_file, timeout_ms, err, errn)) { conn_free(c); return NULL; }
#else
  (void)ca_file;
#endif
  /* the opening handshake */
  uint8_t nonce[16]; char key[32], req[1200];
  if (ows_random(nonce, sizeof nonce)) { snprintf(err, errn, "no random numbers"); conn_free(c); return NULL; }
  b64(nonce, sizeof nonce, key);
  int dflt = (!tls && !strcmp(port, "80")) || (tls && !strcmp(port, "443"));
  int v6 = strchr(host, ':') != NULL;
  int rl = snprintf(req, sizeof req,
                    "GET %s HTTP/1.1\r\nHost: %s%s%s%s%s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: HorizonPlay\r\n\r\n",
                    path, v6 ? "[" : "", host, v6 ? "]" : "", dflt ? "" : ":", dflt ? "" : port, key);
  if (rl <= 0 || rl >= (int)sizeof req || io_write(c, (const uint8_t *)req, (size_t)rl)) { snprintf(err, errn, "the handshake could not be sent"); conn_free(c); return NULL; }
  char *end = NULL;
  while (!end) {
    int left = timeout_ms - (int)(ows_now_ms() - t0);
    if (left <= 0 || c->rlen + 1 >= c->rcap) { snprintf(err, errn, "no answer to the handshake"); conn_free(c); return NULL; }
    int k = io_read(c, c->rbuf + c->rlen, c->rcap - 1 - c->rlen, left);
    if (k < 0) { snprintf(err, errn, "the server closed the connection during the handshake"); conn_free(c); return NULL; }
    c->rlen += (size_t)k; c->rbuf[c->rlen] = 0;
    end = strstr((char *)c->rbuf, "\r\n\r\n");
  }
  size_t hl = (size_t)(end - (char *)c->rbuf) + 4;
  char *hdrs = malloc(hl + 1); memcpy(hdrs, c->rbuf, hl); hdrs[hl] = 0;
  int status = 0; sscanf(hdrs, "HTTP/1.%*d %d", &status);
  uint8_t dig[20]; char acc[80], want[40];
  snprintf(acc, sizeof acc, "%s258EAFA5-E914-47DA-95CA-C5AB0DC85B11", key);
  sha1((const uint8_t *)acc, strlen(acc), dig); b64(dig, 20, want);
  int ok = status == 101 && has_token(hdrs, "Upgrade", "websocket", 0) && has_token(hdrs, "Connection", "upgrade", 0) &&
           has_token(hdrs, "Sec-WebSocket-Accept", want, 1);
  free(hdrs);
  if (!ok) {
    if (status == 429) snprintf(err, errn, "the server refused: too many connections from this address");
    else if (status == 503) snprintf(err, errn, "the server is full or shutting down");
    else snprintf(err, errn, "the server did not accept the WebSocket (HTTP %d)", status);
    conn_free(c); return NULL;
  }
  memmove(c->rbuf, c->rbuf + hl, c->rlen - hl); c->rlen -= hl;   /* frames that came with the answer */
  return c;
}

/* ---- one HTTP request (the stream adapters: OAuth, YouTube, Twitch) ---- */
int ows_http(const char *method, const char *url, const char *headers, const char *body, size_t body_n,
             const char *ca_file, int timeout_ms, int *status_out, char *out, size_t cap, char *err, size_t errn) {
  char host[256], port[16], path[1024]; int tls;
  char dummy[8]; if (!err || !errn) { err = dummy; errn = sizeof dummy; }
  err[0] = 0; if (status_out) *status_out = 0;
  if (!out || !cap) return -1;
  out[0] = 0;
  if (parse_url(url, &tls, host, sizeof host, port, sizeof port, path, sizeof path)) { snprintf(err, errn, "bad address"); return -1; }
#ifndef HORIZON_ONLINE_TLS
  if (tls) { snprintf(err, errn, "this build has no TLS"); return -1; }
#endif
  ows_net_init();
  OwsConn *c = calloc(1, sizeof *c);
  if (!c) return -1;
  c->s = OWS_BAD;
  uint64_t t0 = ows_now_ms();
  int ret = -1;
  size_t cb = 0; char *raw = NULL;
  c->s = tcp_connect(host, port, timeout_ms, err, errn);
  if (c->s == OWS_BAD) goto done;
#ifdef HORIZON_ONLINE_TLS
  if (tls && tls_start(c, host, ca_file, timeout_ms, err, errn)) goto done;
#else
  (void)ca_file;
#endif
  {
    size_t hl = strlen(headers ? headers : "") + strlen(path) + strlen(host) + 256;
    char *req = malloc(hl + body_n + 1);
    if (!req) goto done;
    int dflt = (!tls && !strcmp(port, "80")) || (tls && !strcmp(port, "443"));
    int rl = snprintf(req, hl, "%s %s HTTP/1.1\r\nHost: %s%s%s\r\nUser-Agent: HorizonPlay\r\nAccept: */*\r\nConnection: close\r\n%s"
                      "Content-Length: %u\r\n\r\n", method, path, host, dflt ? "" : ":", dflt ? "" : port,
                      headers ? headers : "", (unsigned)body_n);
    if (rl <= 0 || (size_t)rl >= hl) { free(req); snprintf(err, errn, "request too long"); goto done; }
    if (body_n) memcpy(req + rl, body, body_n);
    int w = io_write(c, (const uint8_t *)req, (size_t)rl + body_n);
    free(req);
    if (w) { snprintf(err, errn, "the request could not be sent"); goto done; }
    t0 = ows_now_ms();   /* the answer has timeout_ms of its own: a long body (a diagnostics upload) took its time to go */
  }
  {
    size_t rcap = 8192; raw = malloc(rcap + 1);
    if (!raw) goto done;
    for (;;) {
      int left = timeout_ms - (int)(ows_now_ms() - t0);
      if (left <= 0) { snprintf(err, errn, "no answer in time"); goto done; }
      if (cb == rcap) {
        if (rcap >= (1u << 20)) { snprintf(err, errn, "answer too long"); goto done; }
        rcap *= 2; char *nr = realloc(raw, rcap + 1); if (!nr) goto done; raw = nr;
      }
      int k = io_read(c, (uint8_t *)raw + cb, rcap - cb, left);
      if (k < 0) break;    /* the end (Connection: close) */
      cb += (size_t)k;
    }
    raw[cb] = 0;
    char *he = strstr(raw, "\r\n\r\n");
    if (!he || sscanf(raw, "HTTP/1.%*d %d", status_out) != 1) { snprintf(err, errn, "no valid HTTP answer"); goto done; }
    *he = 0;
    char *b = he + 4; size_t bn = cb - (size_t)(b - raw);
    size_t o = 0;
    if (has_token(raw, "Transfer-Encoding", "chunked", 0)) {
      while (bn > 0) {
        char *e = memchr(b, '\n', bn); if (!e) break;
        unsigned long cl = strtoul(b, NULL, 16);
        size_t adv = (size_t)(e - b) + 1;
        b += adv; bn -= adv;
        if (cl == 0) break;
        if (cl > bn) cl = bn;
        if (o + cl >= cap) { snprintf(err, errn, "answer too long"); goto done; }
        memcpy(out + o, b, cl); o += cl;
        b += cl; bn -= cl;
        if (bn >= 2) { b += 2; bn -= 2; } else bn = 0;
      }
    } else {
      if (bn >= cap) { snprintf(err, errn, "answer too long"); goto done; }
      memcpy(out, b, bn); o = bn;
    }
    out[o] = 0;
    ret = (int)o;
  }
done:
  free(raw);
  conn_free(c);
  return ret;
}

/* ---- frames ---- */
static int send_frame(OwsConn *c, int op, const uint8_t *p, size_t n) {
  if (c->closed) return -1;
  uint8_t stack[256 + 14], *f = n + 14 <= sizeof stack ? stack : malloc(n + 14);
  if (!f) return -1;
  size_t h = 0;
  f[h++] = (uint8_t)(0x80 | op);
  if (n < 126) f[h++] = (uint8_t)(0x80 | n);
  else if (n < 65536) { f[h++] = 0x80 | 126; f[h++] = (uint8_t)(n >> 8); f[h++] = (uint8_t)n; }
  else { f[h++] = 0x80 | 127; for (int i = 7; i >= 0; i--) f[h++] = (uint8_t)((uint64_t)n >> (8 * i)); }
  uint8_t mask[4]; ows_random(mask, 4);
  memcpy(f + h, mask, 4); h += 4;
  for (size_t i = 0; i < n; i++) f[h + i] = p[i] ^ mask[i & 3];
  int rc = io_write(c, f, h + n);
  if (f != stack) free(f);
  if (rc) c->closed = 1;
  return rc;
}

int ows_send(OwsConn *c, const uint8_t *data, size_t n) { return send_frame(c, 2, data, n); }
int ows_send_text(OwsConn *c, const char *t) { return send_frame(c, 1, (const uint8_t *)t, strlen(t)); }
void ows_want_text(OwsConn *c, int on) { c->want_text = on; }
int ows_ping(OwsConn *c) { return send_frame(c, 9, (const uint8_t *)"hz", 2); }

/* one whole frame from rbuf: 1 (op, payload, fin set), 0 not complete yet, -1 protocol error */
static int take_frame(OwsConn *c, int *op, int *fin, uint8_t **pl, size_t *pn, size_t *used) {
  if (c->rlen < 2) return 0;
  uint8_t *b = c->rbuf;
  if (b[0] & 0x70) return -1;           /* no extensions were agreed */
  if (b[1] & 0x80) return -1;           /* a server never masks */
  size_t h = 2; uint64_t n = b[1] & 0x7f;
  if (n == 126) { if (c->rlen < 4) return 0; n = (uint64_t)b[2] << 8 | b[3]; h = 4; }
  else if (n == 127) { if (c->rlen < 10) return 0; n = 0; for (int i = 0; i < 8; i++) n = n << 8 | b[2 + i]; h = 10; }
  if (n > OWS_MAX_MESSAGE) return -1;
  if (c->rlen < h + n) {
    if (h + n > c->rcap) {   /* grow to hold the frame */
      uint8_t *nb = realloc(c->rbuf, h + (size_t)n + 1); if (!nb) return -1;
      c->rbuf = nb; c->rcap = h + (size_t)n + 1;
    }
    return 0;
  }
  *op = b[0] & 0x0f; *fin = (b[0] & 0x80) != 0; *pl = b + h; *pn = (size_t)n; *used = h + (size_t)n;
  return 1;
}

uint64_t ows_heard_ms(const OwsConn *c) { return c->heard; }

int ows_recv(OwsConn *c, uint8_t *buf, size_t cap, int timeout_ms) {
  uint64_t t0 = ows_now_ms();
  if (c->closed) return -1;
  for (;;) {
    int op, fin; uint8_t *pl; size_t pn, used;
    int r = take_frame(c, &op, &fin, &pl, &pn, &used);
    if (r < 0) { send_frame(c, 8, (const uint8_t *)"\x03\xea", 2); c->sent_close = 1; c->closed = 1; return -1; }   /* 1002 */
    if (r == 1) {
      int ret = 0;
      c->heard = ows_now_ms();
      if (op >= 8) {   /* control */
        if (!fin || pn > 125) { c->closed = 1; return -1; }
        if (op == 9) send_frame(c, 10, pl, pn);
        else if (op == 8) {
          if (!c->sent_close) { send_frame(c, 8, pl, pn >= 2 ? 2 : 0); c->sent_close = 1; }
          c->closed = 1; return -1;
        } else if (op != 10) { c->closed = 1; return -1; }
      } else {
        if (op == 0 ? !c->in_msg : c->in_msg || (op != 1 && op != 2)) { c->closed = 1; return -1; }
        if (op != 0) { c->in_msg = 1; c->msg_bin = op == 2; c->mlen = 0; }
        if (c->mlen + pn > OWS_MAX_MESSAGE) { c->closed = 1; return -1; }
        if (pn) {
          uint8_t *nm = realloc(c->msg, c->mlen + pn); if (!nm) { c->closed = 1; return -1; }
          c->msg = nm; memcpy(c->msg + c->mlen, pl, pn); c->mlen += pn;
        }
        if (fin) {
          c->in_msg = 0;
          if (c->msg_bin || c->want_text) {
            if (c->mlen > cap) { c->closed = 1; return -1; }
            if (c->mlen) memcpy(buf, c->msg, c->mlen);
            ret = (int)c->mlen;
            if (ret == 0) ret = -2;   /* an empty binary message: nothing for the caller, keep reading */
          }
        }
      }
      memmove(c->rbuf, c->rbuf + used, c->rlen - used); c->rlen -= used;
      if (ret > 0) return ret;
      continue;
    }
    int left = timeout_ms - (int)(ows_now_ms() - t0);
    if (left < 0) return 0;
    if (c->rlen == c->rcap) {   /* (take_frame grew it for a long frame; a header never fills 8 KB) */
      uint8_t *nb = realloc(c->rbuf, c->rcap * 2); if (!nb) return -1; c->rbuf = nb; c->rcap *= 2;
    }
    int k = io_read(c, c->rbuf + c->rlen, c->rcap - c->rlen, left);
    if (k < 0) { c->closed = 1; return -1; }
    if (k == 0) return 0;
    c->rlen += (size_t)k;
  }
}

void ows_close(OwsConn *c, uint16_t code) {
  if (!c) return;
  if (!c->closed && !c->sent_close) {
    uint8_t b[2] = { (uint8_t)(code >> 8), (uint8_t)code };
    send_frame(c, 8, b, 2); c->sent_close = 1;
    /* wait briefly for the server's close, so it sees a clean end */
    uint8_t tmp[64]; uint64_t t0 = ows_now_ms();
    while (!c->closed && ows_now_ms() - t0 < 500) if (ows_recv(c, tmp, sizeof tmp, 100) < 0) break;
  }
#ifdef HORIZON_ONLINE_TLS
  if (c->tls) mbedtls_ssl_close_notify(&c->ssl);
#endif
  conn_free(c);
}
