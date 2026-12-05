/* A minimal WebSocket client (RFC 6455) for the online battles: one connection, binary messages, ping/pong and close,
 * over plain TCP (ws://) or TLS (wss://, with mbedTLS when built with HORIZON_ONLINE_TLS). Blocking calls with
 * timeouts, meant for one network thread (online_net.c). Windows, macOS, Linux and Android: BSD sockets / Winsock.
 * No SDL here, so the test driver links it alone. */
#ifndef ONLINE_WS_H
#define ONLINE_WS_H
#include <stddef.h>
#include <stdint.h>

typedef struct OwsConn OwsConn;

#define OWS_MAX_MESSAGE 65536   /* a longer message from the server closes the connection */

/* Connects and does the opening handshake. url: ws://host[:port]/path or wss://... ca_file: PEM file of the trusted
 * roots for wss:// (NULL: the built-in ones, see online_roots.h). The certificate is always verified. On failure
 * returns NULL with a reason in err. */
OwsConn *ows_connect(const char *url, const char *ca_file, int timeout_ms, char *err, size_t errn);
/* Sends one binary message (masked, as a client must). 0 done, -1 the connection failed. */
int ows_send(OwsConn *c, const uint8_t *data, size_t n);
int ows_ping(OwsConn *c);
/* text messages (the stream chat adapters): ows_want_text(c, 1) makes ows_recv deliver them too; ows_send_text sends one */
int ows_send_text(OwsConn *c, const char *text);
void ows_want_text(OwsConn *c, int on);
/* Waits up to timeout_ms for a binary message: its length (copied to buf), 0 if none came, -1 if the connection is
 * over (error, or the server closed it: the close is answered). Pings are answered, pongs and text are skipped. A
 * message longer than cap is an error. */
int ows_recv(OwsConn *c, uint8_t *buf, size_t cap, int timeout_ms);
/* when the last frame of any kind came (ows_now_ms; pongs count, though ows_recv skips them): a quiet link that
 * still answers pings is alive */
uint64_t ows_heard_ms(const OwsConn *c);
/* Sends a close (code 1000 normal, 1001 going away) when the connection is still up, and frees it. */
void ows_close(OwsConn *c, uint16_t code);
/* the system's random generator; 0 done */
int ows_random(void *buf, size_t n);
/* a monotonic clock in milliseconds */
uint64_t ows_now_ms(void);
/* One HTTP(S) request, answered whole: method, url (http:// or https://), extra header lines ("Name: value\r\n" each, or
 * NULL), optional body. The reply body goes to out (NUL-ended, chunked bodies joined); returns its length or -1 with a
 * reason in err; *status_out is the HTTP status. The certificate is always verified (ca_file NULL: the built-in roots). */
int ows_http(const char *method, const char *url, const char *headers, const char *body, size_t body_n,
             const char *ca_file, int timeout_ms, int *status_out, char *out, size_t cap, char *err, size_t errn);
/* whether this build can do wss:// */
int ows_has_tls(void);
#endif
