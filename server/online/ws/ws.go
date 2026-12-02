// Package ws serves the hub over WebSocket.
package ws

import (
	"context"
	"net"
	"net/http"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/coder/websocket"

	"dw1horizon/online/hub"
)

type Options struct {
	// QueueLen: frames waiting for a slow client; past that it is dropped (0: 400). A fighter that comes back gets its
	// match start and up to 256 kept ticks at once (match.Config.HistoryTicks), so it must be well above that.
	QueueLen     int
	WriteTimeout time.Duration // one frame's write; past that the client is dropped (0: 10 s)
	MaxConns     int           // connections in all (0: no limit); past it the upgrade gets 503
	MaxPerAddr   int           // connections from one address (0: no limit); past it the upgrade gets 429
	// RealIPHeader: behind a reverse proxy every connection comes from the proxy's address, so the per-address
	// limit reads the client's address from this header (for example X-Real-IP). Set it only when a proxy you
	// run sets that header; otherwise a client could write it itself. Empty: the TCP peer's address.
	RealIPHeader string
	ReadLimit    int64 // largest frame accepted (0: 4096)
}

// Server accepts WebSocket connections and gives each one a hub session.
type Server struct {
	h   *hub.Hub
	opt Options

	mu       sync.Mutex
	conns    map[*websocket.Conn]context.CancelFunc
	perAddr  map[string]int
	admitted int // connections past admit and not yet released (upgrading or open)
	closing  bool
	wg       sync.WaitGroup

	total, refused, dropped atomic.Int64
}

func New(h *hub.Hub, opt Options) *Server {
	if opt.QueueLen == 0 {
		opt.QueueLen = 400
	}
	if opt.WriteTimeout == 0 {
		opt.WriteTimeout = 10 * time.Second
	}
	if opt.ReadLimit == 0 {
		opt.ReadLimit = 4096
	}
	return &Server{h: h, opt: opt, conns: map[*websocket.Conn]context.CancelFunc{}, perAddr: map[string]int{}}
}

// Handler is New with the default options.
func Handler(h *hub.Hub) http.Handler { return New(h, Options{}) }

// Stats: connections open now, accepted in all, refused by a limit, dropped as too slow.
func (s *Server) Stats() (open int, total, refused, dropped int64) {
	s.mu.Lock()
	open = len(s.conns)
	s.mu.Unlock()
	return open, s.total.Load(), s.refused.Load(), s.dropped.Load()
}

func (s *Server) addr(r *http.Request) string {
	if s.opt.RealIPHeader != "" {
		if v := strings.TrimSpace(strings.Split(r.Header.Get(s.opt.RealIPHeader), ",")[0]); v != "" {
			return v
		}
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

// admit counts a connection from addr, or says which limit refuses it (an HTTP status).
func (s *Server) admit(addr string) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	switch {
	case s.closing:
		return http.StatusServiceUnavailable
	case s.opt.MaxConns > 0 && s.admitted >= s.opt.MaxConns:
		return http.StatusServiceUnavailable
	case s.opt.MaxPerAddr > 0 && s.perAddr[addr] >= s.opt.MaxPerAddr:
		return http.StatusTooManyRequests
	}
	s.perAddr[addr]++
	s.admitted++
	return 0
}

func (s *Server) release(addr string) {
	s.mu.Lock()
	s.admitted--
	if s.perAddr[addr]--; s.perAddr[addr] <= 0 {
		delete(s.perAddr, addr)
	}
	s.mu.Unlock()
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	addr := s.addr(r)
	if st := s.admit(addr); st != 0 {
		s.refused.Add(1)
		http.Error(w, http.StatusText(st), st)
		return
	}
	defer s.release(addr)
	c, err := websocket.Accept(w, r, nil)
	if err != nil {
		return
	}
	s.total.Add(1)
	c.SetReadLimit(s.opt.ReadLimit)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	s.mu.Lock()
	if s.closing {
		s.mu.Unlock()
		c.Close(websocket.StatusGoingAway, "shutting down")
		return
	}
	s.conns[c] = cancel
	s.wg.Add(1)
	s.mu.Unlock()
	defer func() {
		s.mu.Lock()
		delete(s.conns, c)
		s.mu.Unlock()
		s.wg.Done()
	}()
	out := make(chan []byte, s.opt.QueueLen)
	var slow atomic.Bool
	sess := s.h.NewSession(func(b []byte) {
		select {
		case out <- b:
		default:
			if !slow.Swap(true) {
				s.dropped.Add(1)
			}
			cancel() // too slow: drop the connection
		}
	})
	defer sess.Leave()
	go func() {
		for {
			select {
			case b := <-out:
				wctx, wc := context.WithTimeout(ctx, s.opt.WriteTimeout)
				err := c.Write(wctx, websocket.MessageBinary, b)
				wc()
				if err != nil {
					if wctx.Err() == context.DeadlineExceeded && !slow.Swap(true) {
						s.dropped.Add(1)
					}
					cancel()
					return
				}
			case <-ctx.Done():
				return
			}
		}
	}()
	for {
		typ, b, err := c.Read(ctx)
		if err != nil || typ != websocket.MessageBinary || !sess.Handle(b) {
			break
		}
	}
	if ctx.Err() != nil {
		c.CloseNow() // dropped or shut down: no closing handshake with a client that does not read
		return
	}
	// let a final reply (a reject) leave before closing
	time.Sleep(50 * time.Millisecond)
	c.Close(websocket.StatusNormalClosure, "")
}

// CloseAll refuses new connections and closes the open ones (a shutdown, after the matches ended), then waits for
// their handlers to finish.
func (s *Server) CloseAll() {
	s.mu.Lock()
	s.closing = true
	cs := make([]*websocket.Conn, 0, len(s.conns))
	for c := range s.conns {
		cs = append(cs, c)
	}
	s.mu.Unlock()
	var wg sync.WaitGroup
	for _, c := range cs {
		wg.Add(1)
		go func(c *websocket.Conn) {
			defer wg.Done()
			c.Close(websocket.StatusGoingAway, "server shutting down") // waits up to 5 s for the client's close
		}(c)
	}
	wg.Wait()
	s.wg.Wait()
}
