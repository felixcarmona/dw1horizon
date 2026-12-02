package ws

import (
	"net/http/httptest"
	"os"
	"testing"
	"time"

	"context"

	"dw1horizon/online/hub"
	"dw1horizon/online/match"
	"dw1horizon/online/proto"
	"dw1horizon/online/referee"
)

// Two clients over WebSocket play the 46-tick fight through the server, the referee stepping the real module.
func TestMatchOverWebSocket(t *testing.T) {
	dir := os.Getenv("DW_WASM_DIR")
	if dir == "" {
		dir = "/tmp/wasm-triage"
	}
	wasm, e1 := os.ReadFile(dir + "/b2p.wasm")
	img, e2 := os.ReadFile(dir + "/b2p.img")
	if e1 != nil || e2 != nil {
		t.Skip("no b2p.wasm / b2p.img")
	}
	ctx := context.Background()
	mod, err := referee.Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer mod.Close(ctx)
	h := hub.New(hub.Config{NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		f, err := mod.NewFight(ctx, img)
		return match.Config{TicksPerSecond: 200}, f, err
	}})
	srv := httptest.NewServer(Handler(h))
	defer srv.Close()
	a, b := dial(t, srv.URL), dial(t, srv.URL)
	hello(t, a, "1.0.0", 1)
	hello(t, b, "1.0.0", 2)
	send(t, a, proto.TCreateRoom, 1, &proto.Writer{})
	code := (&proto.Reader{B: recv(t, a).Body}).Str()
	recv(t, a)
	send(t, b, proto.TJoinRoom, 2, (&proto.Writer{}).Str(code))
	recv(t, b)
	recv(t, a)
	send(t, a, proto.TStartMatch, 3, &proto.Writer{})
	ticks := 0
	var res proto.Frame
	for res.Type != proto.TResult {
		res = recv(t, b)
		if res.Type == proto.TTick {
			ticks++
			if ticks == 1 {
				send(t, a, proto.TOrder, 0, (&proto.Writer{}).U32(0))
			}
		}
	}
	if ticks != 46 || res.Body[1] != proto.ReasonKO {
		t.Fatalf("ticks %d result %v, want 46 and a KO", ticks, res.Body)
	}
	_ = time.Second
}
