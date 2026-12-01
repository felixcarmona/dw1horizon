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

	"github.com/tetratelabs/wazero"
	"github.com/tetratelabs/wazero/api"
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
	Tick               int
	Done               bool
}

var seq uint64

// New starts a fight from a page image.
func (m *Module) New(ctx context.Context, img []byte) (*Game, error) {
	seq++
	mod, err := m.rt.InstantiateModule(ctx, m.cm, wazero.NewModuleConfig().WithName(fmt.Sprint("game", seq)).WithStartFunctions())
	if err != nil {
		return nil, err
	}
	mem := mod.Memory()
	for o := 0; o+4100 <= len(img); o += 4100 {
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
		tk: mod.ExportedFunction("hw_tick"), pad: uint32(g.Get())}, nil
}

// Step runs one logic tick with the given pad word. It returns true while the fight goes on.
func (g *Game) Step(ctx context.Context, pad uint32) (bool, error) {
	if g.Done {
		return false, nil
	}
	if _, err := g.post.Call(ctx); err != nil {
		return false, err
	}
	f, err := g.finished.Call(ctx)
	if err != nil {
		return false, err
	}
	if f[0] != 0 {
		g.Done = true
		return false, nil
	}
	g.mod.Memory().WriteUint32Le(g.pad, pad)
	if _, err := g.tk.Call(ctx); err != nil {
		return false, err
	}
	g.Tick++
	return true, nil
}

func (g *Game) Close(ctx context.Context) error { return g.mod.Close(ctx) }
