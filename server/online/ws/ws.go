// Package ws serves the hub over WebSocket.
package ws

import (
	"context"
	"net/http"
	"time"

	"github.com/coder/websocket"

	"dw1horizon/online/hub"
)

const queueLen = 64 // frames waiting for a slow client; past that the client is dropped

// Handler accepts WebSocket connections and gives each one a hub session.
func Handler(h *hub.Hub) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		c, err := websocket.Accept(w, r, nil)
		if err != nil {
			return
		}
		c.SetReadLimit(4096)
		ctx, cancel := context.WithCancel(r.Context())
		defer cancel()
		out := make(chan []byte, queueLen)
		s := h.NewSession(func(b []byte) {
			select {
			case out <- b:
			default:
				cancel() // too slow: drop the connection
			}
		})
		defer s.Leave()
		go func() {
			for {
				select {
				case b := <-out:
					wctx, wc := context.WithTimeout(ctx, 10*time.Second)
					err := c.Write(wctx, websocket.MessageBinary, b)
					wc()
					if err != nil {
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
			if err != nil || typ != websocket.MessageBinary || !s.Handle(b) {
				break
			}
		}
		// let a final reply (a reject) leave before closing
		time.Sleep(50 * time.Millisecond)
		c.Close(websocket.StatusNormalClosure, "")
	})
}
