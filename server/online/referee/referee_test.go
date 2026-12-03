package referee

import (
	"context"
	"os"
	"testing"
)

// Needs the files tools/online/wasm_triage/README.md makes; skipped without them.
func TestFightEndsWhereTheEmulatorSays(t *testing.T) {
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
	m, err := Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer m.Close(ctx)
	for i := 0; i < 2; i++ { // twice: two games from one module must not share state
		g, err := m.New(ctx, img)
		if err != nil {
			t.Fatal(err)
		}
		for k := 0; k < 400; k++ {
			ok, err := g.Step(ctx, 0)
			if err != nil {
				t.Fatal(err)
			}
			if !ok {
				break
			}
		}
		// the reference (emulator and node) stops the fight at tick 47: 46 ticks run
		if !g.Done || g.Tick != 46 {
			t.Fatalf("game %d: done=%v ticks=%d, want done after 46", i, g.Done, g.Tick)
		}
		g.Close(ctx)
	}
}
