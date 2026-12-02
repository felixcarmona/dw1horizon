package server

import (
	"context"
	"os"
	"testing"

	"dw1horizon/online/referee"
)

// LoopFight keeps the real fight going (the load test's referee). Needs the files tools/online/wasm_triage/README.md
// makes; skipped without them.
func TestLoopFight(t *testing.T) {
	dir := os.Getenv("DW_WASM_DIR")
	if dir == "" {
		dir = "/tmp/wasm-triage"
	}
	wasm, err1 := os.ReadFile(dir + "/b2p.wasm")
	img, err2 := os.ReadFile(dir + "/b2p.img")
	if err1 != nil || err2 != nil {
		t.Skip("no b2p.wasm / b2p.img")
	}
	ctx := context.Background()
	m, err := referee.Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer m.Close(ctx)
	l := &LoopFight{Mod: m, Img: img, Ctx: ctx}
	defer l.Close()
	for i := 0; i < 300; i++ {
		done, err := l.Step([]uint32{Pads[i/25%len(Pads)], 0})
		if err != nil || done {
			t.Fatalf("tick %d: done %v, err %v (restarts %d)", i+1, done, err, l.Restarts)
		}
	}
	if l.Restarts < 5 {
		t.Fatalf("restarts %d", l.Restarts)
	}
}
