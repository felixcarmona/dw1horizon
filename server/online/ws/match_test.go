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

// Two clients over WebSocket play a fight through the server, the referee stepping the real module from a game's
// tick 0 (DW_REFEREE_DIR: b2p.wasm, start.img; skipped without them). Nobody presses anything, so the 150-tick limit
// ends it and the referee's decision (the higher HP share, both full: a draw) is the result.
func TestMatchOverWebSocket(t *testing.T) {
	dir := os.Getenv("DW_REFEREE_DIR")
	wasm, e1 := os.ReadFile(dir + "/b2p.wasm")
	img, e2 := os.ReadFile(dir + "/start.img")
	if dir == "" || e1 != nil || e2 != nil {
		t.Skip("DW_REFEREE_DIR (b2p.wasm, start.img) not set")
	}
	ctx := context.Background()
	mod, err := referee.Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer mod.Close(ctx)
	h := hub.New(hub.Config{NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		f, err := mod.NewFight(ctx, img)
		return match.Config{TicksPerSecond: 200, TimeLimitTicks: 150}, f, err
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
	if ticks != 150 || res.Body[1] != proto.ReasonTimeLimit {
		t.Fatalf("ticks %d result %v, want 150 and the time limit", ticks, res.Body)
	}
	t.Logf("%d ticks, winner %d reason %d", ticks, res.Body[0], res.Body[1])
	_ = time.Second
}
