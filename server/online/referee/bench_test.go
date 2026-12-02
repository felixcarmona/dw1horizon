package referee

import (
	"context"
	"os"
	"testing"
)

func benchGame(b *testing.B) (*Module, []byte) {
	dir := os.Getenv("DW_WASM_DIR")
	if dir == "" {
		dir = "/tmp/wasm-triage"
	}
	wasm, err1 := os.ReadFile(dir + "/b2p.wasm")
	img, err2 := os.ReadFile(dir + "/b2p.img")
	if err1 != nil || err2 != nil {
		b.Skip("no b2p.wasm / b2p.img")
	}
	m, err := Load(context.Background(), wasm)
	if err != nil {
		b.Fatal(err)
	}
	return m, img
}

// What a referee costs: a fight's start (instance + image), a tick, and the state hash after each tick.
func BenchmarkNewFight(b *testing.B) {
	m, img := benchGame(b)
	ctx := context.Background()
	for b.Loop() {
		f, err := m.NewFight(ctx, img)
		if err != nil {
			b.Fatal(err)
		}
		f.Close()
	}
}

func BenchmarkTickAndHash(b *testing.B) {
	m, img := benchGame(b)
	ctx := context.Background()
	f, _ := m.NewFight(ctx, img)
	for b.Loop() {
		if done, err := f.Step([]uint32{0}); err != nil || done {
			f.Close()
			f, _ = m.NewFight(ctx, img)
		}
	}
	f.Close()
}

func BenchmarkHash(b *testing.B) {
	m, img := benchGame(b)
	ctx := context.Background()
	f, _ := m.NewFight(ctx, img)
	for b.Loop() {
		f.G.hash()
	}
	f.Close()
}
