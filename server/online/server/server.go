// Package server is the online server's process: the WebSocket endpoint, /healthz and /metrics, TLS, the
// maintenance switch, room expiry and the graceful shutdown. cmd/online-server parses flags into Options.
package server

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"sync/atomic"
	"time"

	"dw1horizon/online/hub"
	"dw1horizon/online/ws"
)

type Options struct {
	Addr      string // listen address
	Cert, Key string // TLS certificate and key files; empty: plain (a reverse proxy does TLS)
	// MaintenanceFile: while this file exists the server takes no new rooms or matches; running matches finish.
	// Create it before a deploy, delete it after (no restart needed either way).
	MaintenanceFile string
	// Stamp: the battle stamp of the installed referee package (0: none); reported by /status for the deploy check.
	Stamp uint32
	Drain time.Duration // on shutdown: how long running matches may take to finish (0: 5 minutes)
	// SendBuffer: the kernel send buffer of each connection in bytes (0: the system's, which grows to megabytes).
	// A small one bounds the memory a client that stops reading can hold and drops it sooner.
	SendBuffer  int
	ExpireEvery time.Duration // how often idle rooms are closed (0: 30 s)
	Hub         hub.Config
	WS          ws.Options
	Diag        DiagOptions                      // the players' diagnostics uploads (diag.go); off while Diag.Dir is empty
	Logf        func(format string, args ...any) // nil: log.Printf
}

type Server struct {
	opt      Options
	hub      *hub.Hub
	ws       *ws.Server
	diag     *diagStore
	draining atomic.Bool
}

func New(opt Options) *Server {
	if opt.Drain == 0 {
		opt.Drain = 5 * time.Minute
	}
	if opt.ExpireEvery == 0 {
		opt.ExpireEvery = 30 * time.Second
	}
	if opt.Logf == nil {
		opt.Logf = log.Printf
	}
	s := &Server{opt: opt}
	cfg := opt.Hub
	prev := cfg.Closed
	cfg.Closed = func() bool { return s.Closed() || (prev != nil && prev()) }
	if cfg.Logf == nil {
		cfg.Logf = opt.Logf
	}
	s.hub = hub.New(cfg)
	s.ws = ws.New(s.hub, opt.WS)
	s.diag = newDiagStore(opt.Diag, opt.WS.RealIPHeader, opt.Logf)
	return s
}

func (s *Server) Hub() *hub.Hub { return s.hub }

// Maintenance: the flag file exists.
func (s *Server) Maintenance() bool {
	if s.opt.MaintenanceFile == "" {
		return false
	}
	_, err := os.Stat(s.opt.MaintenanceFile)
	return err == nil
}

// Closed: no new rooms or matches (maintenance, or shutting down).
func (s *Server) Closed() bool { return s.draining.Load() || s.Maintenance() }

func (s *Server) Mux() *http.ServeMux {
	mux := http.NewServeMux()
	mux.Handle("/ws", s.ws)
	mux.HandleFunc("/diag", s.diag.handle)
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		switch {
		case s.draining.Load():
			http.Error(w, "draining", http.StatusServiceUnavailable)
		case s.Maintenance():
			fmt.Fprintln(w, "ok maintenance") // alive: running matches go on, a load balancer keeps it
		default:
			fmt.Fprintln(w, "ok")
		}
	})
	// /status: what the deploy check (tools/online/check_deploy.py) compares with the sources and the release being
	// cut. Not in the proxy's public paths (only /healthz and /ws are): reach it on the loopback address.
	mux.HandleFunc("/status", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"stamp": s.opt.Stamp, "min_version": s.hub.MinVersion(), "allow_dev": s.opt.Hub.AllowDev})
	})
	mux.HandleFunc("/metrics", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		st := s.hub.Stats()
		open, total, refused, dropped := s.ws.Stats()
		b2i := func(b bool) int {
			if b {
				return 1
			}
			return 0
		}
		for _, l := range []struct {
			name, typ, help string
			v               any
		}{
			{"online_connections", "gauge", "WebSocket connections open", open},
			{"online_connections_total", "counter", "WebSocket connections accepted", total},
			{"online_connections_refused_total", "counter", "connections refused by a limit", refused},
			{"online_connections_dropped_total", "counter", "clients dropped as too slow", dropped},
			{"online_rooms", "gauge", "rooms open", st.Rooms},
			{"online_rooms_total", "counter", "rooms created", st.RoomsTotal},
			{"online_rooms_expired_total", "counter", "rooms closed by expiry", st.Expired},
			{"online_matches", "gauge", "matches running", st.Matches},
			{"online_matches_total", "counter", "matches started", st.MatchesTotal},
			{"online_ticks_total", "counter", "ticks closed, all matches", st.Ticks},
			{"online_version_rejects_total", "counter", "hellos refused by the version gate", st.Rejected},
			{"online_maintenance", "gauge", "1 while new matches are refused", b2i(s.Closed())},
		} {
			fmt.Fprintf(w, "# HELP %s %s\n# TYPE %s %s\n%s %v\n", l.name, l.help, l.name, l.typ, l.name, l.v)
		}
	})
	return mux
}

type sndbufListener struct {
	net.Listener
	n int
}

func (l sndbufListener) Accept() (net.Conn, error) {
	c, err := l.Listener.Accept()
	if tc, ok := c.(*net.TCPConn); ok {
		tc.SetWriteBuffer(l.n)
	}
	return c, err
}

// Run serves until ctx ends, then shuts down gracefully: no new rooms or matches, running matches finish (up to
// Drain), then every connection is closed with "going away". ready, if not nil, gets the bound address.
func (s *Server) Run(ctx context.Context, ready func(addr string)) error {
	ln, err := net.Listen("tcp", s.opt.Addr)
	if err != nil {
		return err
	}
	if s.opt.SendBuffer > 0 {
		ln = sndbufListener{ln, s.opt.SendBuffer}
	}
	if s.opt.Cert != "" {
		cert, err := tls.LoadX509KeyPair(s.opt.Cert, s.opt.Key)
		if err != nil {
			ln.Close()
			return err
		}
		ln = tls.NewListener(ln, &tls.Config{Certificates: []tls.Certificate{cert}, MinVersion: tls.VersionTLS12})
	}
	hs := &http.Server{Handler: s.Mux(), ReadHeaderTimeout: 10 * time.Second}
	errc := make(chan error, 1)
	go func() { errc <- hs.Serve(ln) }()
	if ready != nil {
		ready(ln.Addr().String())
	}
	s.opt.Logf("online server: listening on %s (tls %v)", ln.Addr(), s.opt.Cert != "")
	tk := time.NewTicker(s.opt.ExpireEvery)
	defer tk.Stop()
	for {
		select {
		case err := <-errc:
			return err
		case <-tk.C:
			if n := s.hub.Expire(); n > 0 {
				s.opt.Logf("online server: %d idle rooms closed", n)
			}
			continue
		case <-ctx.Done():
		}
		break
	}
	s.draining.Store(true)
	s.opt.Logf("online server: shutting down, %d matches running", s.hub.Matches())
	deadline := time.Now().Add(s.opt.Drain)
	for s.hub.Matches() > 0 && time.Now().Before(deadline) {
		time.Sleep(100 * time.Millisecond)
	}
	if n := s.hub.Matches(); n > 0 {
		s.opt.Logf("online server: %d matches still running at the drain limit, closing them", n)
	}
	sctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	err = hs.Shutdown(sctx) // stops listening; the WebSocket connections are hijacked, so they are closed here:
	s.ws.CloseAll()
	if errors.Is(err, http.ErrServerClosed) {
		err = nil
	}
	s.opt.Logf("online server: stopped")
	return err
}
