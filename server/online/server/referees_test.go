package server

import (
	"context"
	"os"
	"testing"

	"dw1horizon/online/referee"
)

// LoopFight keeps the real fight going (the load test's referee). Needs DW_REFEREE_DIR with b2p.wasm and start.img
// (tools/online/wasm_triage/README.md, "The online referee"); skipped without them.
func TestLoopFight(t *testing.T) {
	dir := os.Getenv("DW_REFEREE_DIR")
	wasm, err1 := os.ReadFile(dir + "/b2p.wasm")
	img, err2 := os.ReadFile(dir + "/start.img")
	if dir == "" || err1 != nil || err2 != nil {
		t.Skip("DW_REFEREE_DIR (b2p.wasm, start.img) not set")
	}
	ctx := context.Background()
	m, err := referee.Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer m.Close(ctx)
	l := &LoopFight{Mod: m, Img: img, Ctx: ctx, Seed: 0x1234567, Limit: 100}
	defer l.Close()
	for i := 0; i < 600; i++ {
		done, err := l.Step([]uint32{Pads[i/25%len(Pads)], 0})
		if err != nil || done {
			t.Fatalf("tick %d: done %v, err %v (restarts %d)", i+1, done, err, l.Restarts)
		}
	}
	if l.Restarts < 5 {
		t.Fatalf("restarts %d", l.Restarts)
	}
}
