package server

// Protocol conformance: scripted WebSocket clients against the whole server (go test -race ./server/).

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"

	"github.com/coder/websocket"

	"dw1horizon/online/hub"
	"dw1horizon/online/match"
	"dw1horizon/online/proto"
	"dw1horizon/online/ws"
)

type hubCfg = hub.Config
type wsOpts = ws.Options

func Hub(nm func(int, []byte) (match.Config, match.Referee, error)) hub.Config {
	return hub.Config{NewMatch: nm}
}

type srv struct {
	s      *Server
	addr   string
	cancel context.CancelFunc
	done   chan error
	scheme string
	tls    *tls.Config
}

func start(t *testing.T, o Options) *srv {
	t.Helper()
	if o.Addr == "" {
		o.Addr = "127.0.0.1:0"
	}
	if o.Logf == nil {
		o.Logf = t.Logf
	}
	s := New(o)
	ctx, cancel := context.WithCancel(context.Background())
	r := &srv{s: s, cancel: cancel, done: make(chan error, 1), scheme: "ws"}
	ready := make(chan string, 1)
	go func() { r.done <- s.Run(ctx, func(a string) { ready <- a }) }()
	select {
	case r.addr = <-ready:
	case err := <-r.done:
		t.Fatal(err)
	}
	t.Cleanup(func() { cancel(); <-r.done })
	return r
}

func (r *srv) url(path string) string {
	h := "http"
	if r.scheme == "wss" {
		h = "https"
	}
	if path == "/ws" {
		return r.scheme + "://" + r.addr + path
	}
	return h + "://" + r.addr + path
}

func (r *srv) httpClient() *http.Client {
	return &http.Client{Transport: &http.Transport{TLSClientConfig: r.tls}, Timeout: 5 * time.Second}
}

func (r *srv) get(t *testing.T, path string) (int, string) {
	resp, err := r.httpClient().Get(r.url(path))
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(b)
}

type cl struct {
	t   testing.TB
	c   *websocket.Conn
	ctx context.Context
}

func (r *srv) dial(t testing.TB, hdr http.Header, rcvbuf int) (*cl, *http.Response, error) {
	ctx := context.Background()
	tr := &http.Transport{TLSClientConfig: r.tls}
	if rcvbuf > 0 {
		tr.DialContext = (&net.Dialer{Control: func(network, address string, c syscall.RawConn) error {
			return c.Control(func(fd uintptr) { syscall.SetsockoptInt(int(fd), syscall.SOL_SOCKET, syscall.SO_RCVBUF, rcvbuf) })
		}}).DialContext
	}
	c, resp, err := websocket.Dial(ctx, r.url("/ws"), &websocket.DialOptions{HTTPClient: &http.Client{Transport: tr}, HTTPHeader: hdr})
	if err != nil {
		return nil, resp, err
	}
	c.SetReadLimit(1 << 20)
	return &cl{t: t, c: c, ctx: ctx}, resp, nil
}

func (r *srv) client(t testing.TB) *cl {
	c, _, err := r.dial(t, nil, 0)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { c.c.CloseNow() })
	return c
}

func (c *cl) send(typ uint8, req uint16, w *proto.Writer) {
	if err := c.c.Write(c.ctx, websocket.MessageBinary, proto.Frame{Type: typ, Req: req, Body: w.B}.Encode()); err != nil {
		c.t.Errorf("write: %v", err)
	}
}

func (c *cl) raw(b []byte) error { return c.c.Write(c.ctx, websocket.MessageBinary, b) }

// recv: the next frame, or an error (closed, timeout).
func (c *cl) recv(d time.Duration) (proto.Frame, error) {
	ctx, cancel := context.WithTimeout(c.ctx, d)
	defer cancel()
	_, b, err := c.c.Read(ctx)
	if err != nil {
		return proto.Frame{}, err
	}
	return proto.Decode(b)
}

// until: frames until one of type typ (the others are returned too, in order).
func (c *cl) until(typ uint8) (proto.Frame, []proto.Frame) {
	var seen []proto.Frame
	for {
		f, err := c.recv(10 * time.Second)
		if err != nil {
			c.t.Errorf("waiting for type %d: %v (got %d frames)", typ, err, len(seen))
			return proto.Frame{}, seen
		}
		if f.Type == typ {
			return f, seen
		}
		seen = append(seen, f)
	}
}

func (c *cl) hello(ver string, key byte) proto.Frame {
	k := make([]byte, 16)
	k[0], k[15] = key, key^0x5a
	c.send(proto.THello, 1, (&proto.Writer{}).Str(ver).Bytes(k))
	f, err := c.recv(5 * time.Second)
	if err != nil {
		c.t.Errorf("hello: %v", err)
	}
	return f
}

// closed: the server ends the connection within d.
func (c *cl) closed(d time.Duration) bool {
	deadline := time.Now().Add(d)
	for time.Now().Before(deadline) {
		if _, err := c.recv(time.Until(deadline)); err != nil {
			return !strings.Contains(err.Error(), "deadline")
		}
	}
	return false
}

// room: a creates a room, b joins it; returns the code.
func room(t testing.TB, a, b *cl) string {
	a.send(proto.TCreateRoom, 2, &proto.Writer{})
	f, _ := a.until(proto.TRoomCreated)
	code := (&proto.Reader{B: f.Body}).Str()
	a.until(proto.TRoomState)
	b.send(proto.TJoinRoom, 3, (&proto.Writer{}).Str(code))
	b.until(proto.TRoomState)
	a.until(proto.TRoomState)
	return code
}

func stubMatch(ticks, tps int) func(int, []byte) (match.Config, match.Referee, error) {
	return func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: tps}, NewCountRef(ticks), nil
	}
}

// Many rooms at once, each a full match: every client sees ticks 1..N in order, with the pads it and the other sent,
// its hashes (computed like CountRef) never draw a TDesync, and the result is a KO for fighter 0.
func TestParallelRooms(t *testing.T) {
	const rooms, ticks = 12, 60
	r := start(t, Options{Hub: Hub(stubMatch(ticks, 200))})
	var wg sync.WaitGroup
	for i := 0; i < rooms; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			a, b := r.client(t), r.client(t)
			if f := a.hello("1.0.0", byte(2*i+1)); f.Type != proto.TWelcome {
				t.Errorf("room %d: hello %v", i, f)
				return
			}
			b.hello("1.0.0", byte(2*i+2))
			room(t, a, b)
			a.send(proto.TStartMatch, 4, &proto.Writer{})
			var pw sync.WaitGroup
			for k, c := range []*cl{a, b} {
				pw.Add(1)
				go func(k int, c *cl) {
					defer pw.Done()
					st, _ := c.until(proto.TMatchStart)
					if st.Body[0] != byte(k) || st.Body[1] != 2 || st.Body[2] != 200 || len(st.Body) != 11 {
						t.Errorf("room %d fighter %d: start %v", i, k, st.Body)
					}
					ref := NewCountRef(0)
					want := 1
					pad := uint32(0x10 << k)
					c.send(proto.TOrder, 0, (&proto.Writer{}).U32(pad))
					for {
						f, err := c.recv(10 * time.Second)
						if err != nil {
							t.Errorf("room %d fighter %d: %v", i, k, err)
							return
						}
						switch f.Type {
						case proto.TTick:
							rd := &proto.Reader{B: f.Body}
							tick, n := int(rd.U32()), int(rd.U8())
							pads := make([]uint32, n)
							for j := range pads {
								pads[j] = rd.U32()
							}
							if tick != want || n != 2 || rd.Err != nil {
								t.Errorf("room %d fighter %d: tick %d want %d", i, k, tick, want)
								return
							}
							want++
							ref.Step(pads)
							c.send(proto.THash, 0, (&proto.Writer{}).U32(uint32(tick)).U32(ref.Hash()))
						case proto.TDesync:
							t.Errorf("room %d fighter %d: desync %v", i, k, f.Body)
						case proto.TResult:
							if want-1 != ticks || f.Body[0] != 0 || f.Body[1] != proto.ReasonKO {
								t.Errorf("room %d fighter %d: result %v after %d ticks", i, k, f.Body, want-1)
							}
							return
						}
					}
				}(k, c)
			}
			pw.Wait()
		}(i)
	}
	wg.Wait()
	_, m := r.get(t, "/metrics")
	if !strings.Contains(m, fmt.Sprintf("online_matches_total %d", rooms)) || !strings.Contains(m, fmt.Sprintf("online_ticks_total %d", rooms*ticks)) {
		t.Error("metrics after the matches:\n", m)
	}
}

// A client that stops reading is dropped; its opponent wins on disconnect, and the server goes on.
func TestSlowClientDropped(t *testing.T) {
	r := start(t, Options{Hub: Hub(func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: 250, DisconnectTicks: 50}, NewCountRef(0), nil
	}), WS: smallWS(), SendBuffer: 4096})
	a := r.client(t)
	slow, _, err := r.dial(t, nil, 1024)
	if err != nil {
		t.Fatal(err)
	}
	defer slow.c.CloseNow()
	a.hello("1.0.0", 1)
	slow.hello("1.0.0", 2)
	room(t, a, slow)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	// slow reads nothing from now on; a reads everything
	res, _ := a.until(proto.TResult)
	if len(res.Body) < 2 || res.Body[0] != 0 || res.Body[1] != proto.ReasonDisconnect {
		t.Fatal("a wins when the slow client is dropped", res.Body)
	}
	if _, _, _, dropped := r.s.ws.Stats(); dropped < 1 {
		t.Fatal("no drop counted")
	}
	c := r.client(t)
	if c.hello("1.0.0", 3).Type != proto.TWelcome {
		t.Fatal("server still answers")
	}
}

func smallWS() (o wsOpts) {
	o.QueueLen = 16
	o.WriteTimeout = 300 * time.Millisecond
	return
}

// Malformed frames close the connection (with an error frame where the protocol has one); the server stays up.
func TestMalformedFrames(t *testing.T) {
	r := start(t, Options{Hub: Hub(nil), WS: wsOpts{ReadLimit: 512}})
	cases := []struct {
		name  string
		hello bool
		do    func(c *cl)
		err   uint8 // the TError code expected before the close (0: none)
	}{
		{"short", false, func(c *cl) { c.raw([]byte{1, 1}) }, 0},
		{"version", false, func(c *cl) { c.raw([]byte{2, proto.THello, 0, 1}) }, 0},
		{"text", false, func(c *cl) { c.c.Write(c.ctx, websocket.MessageText, []byte("hello")) }, 0},
		{"too big", true, func(c *cl) { c.raw(make([]byte, 600)) }, 0},
		{"no hello", false, func(c *cl) { c.send(proto.TCreateRoom, 9, &proto.Writer{}) }, proto.ErrNoHello},
		{"short key", false, func(c *cl) { c.send(proto.THello, 1, (&proto.Writer{}).Str("1.0.0").Bytes([]byte{1, 2})) }, 0},
		{"second hello", true, func(c *cl) {
			c.send(proto.THello, 1, (&proto.Writer{}).Str("1.0.0").Bytes(make([]byte, 16)))
		}, 0},
		{"truncated join", true, func(c *cl) { c.send(proto.TJoinRoom, 5, (&proto.Writer{}).U8(9)) }, proto.ErrBadFrame},
		{"unknown type", true, func(c *cl) { c.send(60, 5, &proto.Writer{}) }, proto.ErrBadFrame},
	}
	for i, tc := range cases {
		c := r.client(t)
		if tc.hello && c.hello("1.0.0", byte(i+1)).Type != proto.TWelcome {
			t.Fatal(tc.name, "hello")
		}
		tc.do(c)
		if tc.err != 0 {
			f, err := c.recv(2 * time.Second)
			if err != nil || f.Type != proto.TError || f.Body[0] != tc.err {
				t.Errorf("%s: want error %d, got %v %v", tc.name, tc.err, f, err)
			}
		}
		if !c.closed(3 * time.Second) {
			t.Errorf("%s: connection not closed", tc.name)
		}
	}
	// orders and hashes outside a match are ignored, not fatal
	c := r.client(t)
	c.hello("1.0.0", 99)
	c.send(proto.TOrder, 0, (&proto.Writer{}).U32(1))
	c.send(proto.THash, 0, (&proto.Writer{}).U32(1).U32(2))
	c.send(proto.TCreateRoom, 7, &proto.Writer{})
	if f, _ := c.until(proto.TRoomCreated); f.Req != 7 {
		t.Error("still serving after stray orders")
	}
	if code, _ := r.get(t, "/healthz"); code != 200 {
		t.Error("healthz", code)
	}
}

func TestVersionGate(t *testing.T) {
	r := start(t, Options{Hub: hubCfg{MinVersion: "0.0.12"}})
	for v, ok := range map[string]bool{"0.0.12": true, "0.1.0": true, "0.0.11": false, "DEV": false, "0.0.12-dev.1": false, "": false} {
		c := r.client(t)
		f := c.hello(v, 1)
		if ok != (f.Type == proto.TWelcome) {
			t.Errorf("%q: got type %d", v, f.Type)
		}
		if !ok {
			rd := &proto.Reader{B: f.Body}
			if f.Type != proto.TReject || rd.U8() != proto.RejectVersion || rd.Str() != "0.0.12" {
				t.Errorf("%q: reject %v", v, f)
			}
			if !c.closed(3 * time.Second) {
				t.Errorf("%q: not closed after the reject", v)
			}
		}
	}
	st := start(t, Options{Hub: hubCfg{MinVersion: "0.0.12", AllowDev: true}})
	if st.client(t).hello("0.0.12-dev.1", 1).Type != proto.TWelcome {
		t.Error("staging takes a dev build")
	}
}

func TestConnectionLimits(t *testing.T) {
	r := start(t, Options{Hub: Hub(nil), WS: wsOpts{MaxPerAddr: 2, MaxConns: 3, RealIPHeader: "X-Real-IP"}})
	h := func(ip string) http.Header { return http.Header{"X-Real-IP": {ip}} }
	var keep []*cl
	for i := 0; i < 2; i++ {
		c, _, err := r.dial(t, h("192.0.2.1"), 0)
		if err != nil {
			t.Fatal(err)
		}
		keep = append(keep, c)
	}
	if _, resp, err := r.dial(t, h("192.0.2.1"), 0); err == nil || resp == nil || resp.StatusCode != http.StatusTooManyRequests {
		t.Fatal("third from one address must get 429", err)
	}
	c, _, err := r.dial(t, h("192.0.2.2"), 0)
	if err != nil {
		t.Fatal("another address is fine", err)
	}
	keep = append(keep, c)
	if _, resp, err := r.dial(t, h("192.0.2.3"), 0); err == nil || resp == nil || resp.StatusCode != http.StatusServiceUnavailable {
		t.Fatal("past the total cap: 503", err)
	}
	keep[0].c.Close(websocket.StatusNormalClosure, "")
	time.Sleep(100 * time.Millisecond)
	if c, _, err := r.dial(t, h("192.0.2.1"), 0); err != nil {
		t.Fatal("a freed slot is usable again", err)
	} else {
		c.c.CloseNow()
	}
	for _, c := range keep {
		c.c.CloseNow()
	}
}

func TestMaintenanceFile(t *testing.T) {
	flag := filepath.Join(t.TempDir(), "closed")
	r := start(t, Options{MaintenanceFile: flag, Hub: Hub(stubMatch(40, 200))})
	a, b := r.client(t), r.client(t)
	a.hello("1.0.0", 1)
	b.hello("1.0.0", 2)
	room(t, a, b)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	a.until(proto.TMatchStart)
	if err := os.WriteFile(flag, nil, 0o644); err != nil {
		t.Fatal(err)
	}
	// the running match finishes
	if f, _ := b.until(proto.TResult); f.Body[1] != proto.ReasonKO {
		t.Fatal("running match ends normally", f.Body)
	}
	a.send(proto.TStartMatch, 5, &proto.Writer{})
	if f, _ := a.until(proto.TError); f.Body[0] != proto.ErrClosed {
		t.Fatal("no new match in maintenance", f.Body)
	}
	c := r.client(t)
	c.hello("1.0.0", 3)
	c.send(proto.TCreateRoom, 6, &proto.Writer{})
	if f, _ := c.until(proto.TError); f.Body[0] != proto.ErrClosed {
		t.Fatal("no new room in maintenance")
	}
	if code, body := r.get(t, "/healthz"); code != 200 || !strings.Contains(body, "maintenance") {
		t.Error("healthz in maintenance", code, body)
	}
	if _, m := r.get(t, "/metrics"); !strings.Contains(m, "online_maintenance 1") {
		t.Error("metrics flag")
	}
	os.Remove(flag)
	a.send(proto.TStartMatch, 7, &proto.Writer{})
	if f, _ := a.until(proto.TMatchStart); f.Type != proto.TMatchStart {
		t.Fatal("open again")
	}
}

// Shutdown: a running match finishes, nothing new starts, then the connections close with "going away".
func TestGracefulShutdown(t *testing.T) {
	r := start(t, Options{Hub: Hub(stubMatch(100, 100)), Drain: 10 * time.Second})
	a, b := r.client(t), r.client(t)
	a.hello("1.0.0", 1)
	b.hello("1.0.0", 2)
	room(t, a, b)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	a.until(proto.TMatchStart)
	r.cancel()
	time.Sleep(50 * time.Millisecond)
	if code, _ := r.get(t, "/healthz"); code != http.StatusServiceUnavailable {
		t.Error("healthz while draining", code)
	}
	f, seen := b.until(proto.TResult)
	ticks := 0
	for _, s := range seen {
		if s.Type == proto.TTick {
			ticks++
		}
	}
	if f.Body[1] != proto.ReasonKO || ticks < 90 {
		t.Fatal("the match ran to its end", ticks, f.Body)
	}
	_, err := a.recv(5 * time.Second)
	for err == nil {
		_, err = a.recv(5 * time.Second)
	}
	if websocket.CloseStatus(err) != websocket.StatusGoingAway {
		t.Fatal("close status", err)
	}
	select {
	case err := <-r.done:
		r.done <- err
	case <-time.After(10 * time.Second):
		t.Fatal("Run did not return")
	}
}

// TLS with -cert/-key and a self-signed certificate made here (nothing is committed).
func TestTLS(t *testing.T) {
	dir := t.TempDir()
	certPEM, keyPEM := selfSigned(t)
	cert, key := filepath.Join(dir, "cert.pem"), filepath.Join(dir, "key.pem")
	os.WriteFile(cert, certPEM, 0o644)
	os.WriteFile(key, keyPEM, 0o600)
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(certPEM)
	r := start(t, Options{Cert: cert, Key: key, Hub: Hub(stubMatch(5, 100))})
	r.scheme, r.tls = "wss", &tls.Config{RootCAs: pool, ServerName: "localhost"}
	if code, _ := r.get(t, "/healthz"); code != 200 {
		t.Fatal("healthz over https", code)
	}
	a, b := r.client(t), r.client(t)
	a.hello("1.0.0", 1)
	b.hello("1.0.0", 2)
	room(t, a, b)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	if f, _ := b.until(proto.TResult); f.Body[1] != proto.ReasonKO {
		t.Fatal("match over TLS")
	}
	// a client that does not trust the certificate cannot connect
	r.tls = &tls.Config{}
	if _, _, err := r.dial(t, nil, 0); err == nil {
		t.Fatal("untrusted certificate accepted")
	}
}

// selfSigned makes a certificate for localhost and 127.0.0.1 (also used by the C client's wss test, see
// tools/player/test_online_net.c).
func selfSigned(t testing.TB) (certPEM, keyPEM []byte) {
	k, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	tmpl := &x509.Certificate{
		SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "localhost"},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(24 * time.Hour),
		DNSNames: []string{"localhost"}, IPAddresses: []net.IP{net.ParseIP("127.0.0.1")},
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
		BasicConstraintsValid: true, IsCA: true,
	}
	der, err := x509.CreateCertificate(rand.Reader, tmpl, tmpl, &k.PublicKey, k)
	if err != nil {
		t.Fatal(err)
	}
	kb, _ := x509.MarshalECPrivateKey(k)
	return pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: kb})
}

func TestStatus(t *testing.T) {
	f := filepath.Join(t.TempDir(), "min")
	os.WriteFile(f, []byte("0.0.13"), 0o644)
	r := start(t, Options{Stamp: 79229001, Hub: hubCfg{MinVersion: "0.0.12", MinVersionFile: f, AllowDev: true}})
	code, body := r.get(t, "/status")
	var st struct {
		Stamp      uint32 `json:"stamp"`
		MinVersion string `json:"min_version"`
		AllowDev   bool   `json:"allow_dev"`
	}
	if code != 200 || json.Unmarshal([]byte(body), &st) != nil || st.Stamp != 79229001 || st.MinVersion != "0.0.13" || !st.AllowDev {
		t.Errorf("status %d %q", code, body)
	}
}
