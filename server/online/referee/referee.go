// Package referee runs the battle module (the game's own combat code built to
// WebAssembly) so the server can step a fight with the same orders as the clients.
//
// A Module is compiled once and shared; every fight is a Game with its own memory.
// The start state is a page image (4 KB records: u32 offset, 4096 bytes), see
// tools/online/wasm_triage/patch.mjs; Phase 1 replaces it with a state format
// the game itself produces.
package referee

import (
	"context"
	"encoding/binary"
	"fmt"
	"sync/atomic"

	"github.com/tetratelabs/wazero"
	"github.com/tetratelabs/wazero/api"
	"github.com/tetratelabs/wazero/experimental"
)

type Module struct {
	rt wazero.Runtime
	cm wazero.CompiledModule
}

// Load compiles the module and gives every import the harness needs.
// Imports the battle does not need return 0.
func Load(ctx context.Context, wasm []byte) (*Module, error) {
	rt := wazero.NewRuntimeWithConfig(ctx, wazero.NewRuntimeConfigCompiler())
	cm, err := rt.CompileModule(ctx, wasm)
	if err != nil {
		return nil, err
	}
	hosts := map[string]wazero.HostModuleBuilder{}
	for _, f := range cm.ImportedFunctions() {
		mod, name, _ := f.Import()
		b, ok := hosts[mod]
		if !ok {
			b = rt.NewHostModuleBuilder(mod)
			hosts[mod] = b
		}
		n := name
		b.NewFunctionBuilder().WithGoModuleFunction(api.GoModuleFunc(func(_ context.Context, m api.Module, st []uint64) {
			if n == "bzero" {
				m.Memory().Write(uint32(st[0]), make([]byte, uint32(st[1])))
				return
			}
			for i := range st {
				st[i] = 0
			}
		}), f.ParamTypes(), f.ResultTypes()).Export(name)
	}
	for _, b := range hosts {
		if _, err := b.Instantiate(ctx); err != nil {
			return nil, err
		}
	}
	return &Module{rt: rt, cm: cm}, nil
}

func (m *Module) Close(ctx context.Context) error { return m.rt.Close(ctx) }

type Game struct {
	mod                api.Module
	post, finished, tk api.Function
	pad                uint32
	pages              []uint32
	posted             bool
	Tick               int
	Done               bool
}

var seq atomic.Uint64 // module instance names (fights start from many goroutines)

// New starts a fight from a page image.
func (m *Module) New(ctx context.Context, img []byte) (*Game, error) {
	mod, err := m.rt.InstantiateModule(experimental.WithMemoryAllocator(ctx, memAlloc), m.cm, wazero.NewModuleConfig().WithName(fmt.Sprint("game", seq.Add(1))).WithStartFunctions())
	if err != nil {
		return nil, err
	}
	mem := mod.Memory()
	var pages []uint32
	for o := 0; o+4100 <= len(img); o += 4100 {
		pages = append(pages, binary.LittleEndian.Uint32(img[o:]))
		if !mem.Write(binary.LittleEndian.Uint32(img[o:]), img[o+4:o+4100]) {
			return nil, fmt.Errorf("image page %d outside memory", o/4100)
		}
	}
	g := mod.ExportedGlobal("hw_pad")
	if g == nil {
		return nil, fmt.Errorf("module has no hw_pad")
	}
	if _, err := mod.ExportedFunction("hw_gte_init").Call(ctx); err != nil {
		return nil, err
	}
	return &Game{mod: mod, post: mod.ExportedFunction("hw_post"), finished: mod.ExportedFunction("hw_finished"),
		tk: mod.ExportedFunction("hw_tick"), pad: uint32(g.Get()), pages: pages}, nil
}

// Finished runs the second half of the last tick (the harness's hw_post) once and says whether the
// fight is over; the next Step does not repeat it.
func (g *Game) Finished(ctx context.Context) (bool, error) {
	if g.Done {
		return true, nil
	}
	if !g.posted {
		if _, err := g.post.Call(ctx); err != nil {
			return false, err
		}
		g.posted = true
		f, err := g.finished.Call(ctx)
		if err != nil {
			return false, err
		}
		g.Done = f[0] != 0
	}
	return g.Done, nil
}

// Step runs one logic tick with the given pad word. It returns false, without running a tick,
// when the fight is over.
func (g *Game) Step(ctx context.Context, pad uint32) (bool, error) {
	done, err := g.Finished(ctx)
	if err != nil || done {
		return false, err
	}
	g.posted = false
	g.mod.Memory().WriteUint32Le(g.pad, pad)
	if _, err := g.tk.Call(ctx); err != nil {
		return false, err
	}
	g.Tick++
	return true, nil
}

func (g *Game) Close(ctx context.Context) error { return g.mod.Close(ctx) }

// Fight adapts a Game to the match package's Referee. The module has one pad (the partner's), so
// fighter 0's pad drives it until the module takes one per fighter.
type Fight struct {
	G    *Game
	Ctx  context.Context
	img  []byte
	last uint32
}

func (m *Module) NewFight(ctx context.Context, img []byte) (*Fight, error) {
	g, err := m.New(ctx, img)
	if err != nil {
		return nil, err
	}
	return &Fight{G: g, Ctx: ctx, img: img}, nil
}

func (f *Fight) Step(pads []uint32) (bool, error) {
	var p uint32
	if len(pads) > 0 {
		p = pads[0]
	}
	ok, err := f.G.Step(f.Ctx, p)
	if err != nil {
		return true, err
	}
	f.last = f.G.hash()
	if !ok {
		return true, nil
	}
	return f.G.Finished(f.Ctx)
}

func (f *Fight) Hash() uint32 { return f.last }

// Close frees the fight's module instance (the hub calls it when the match ends).
func (f *Fight) Close() { f.G.Close(f.Ctx) }

// Winner is not known yet: the module does not report who is ahead. Draw.
func (f *Fight) Winner() int { return -1 }

// hash covers the pages the start image wrote (the game's globals and heap), FNV-1a.
func (g *Game) hash() uint32 {
	h := uint32(2166136261)
	mem := g.mod.Memory()
	for _, o := range g.pages {
		b, _ := mem.Read(o, 4096)
		for _, c := range b {
			h = (h ^ uint32(c)) * 16777619
		}
	}
	return h
}
