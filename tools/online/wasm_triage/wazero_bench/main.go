package main

import (
	"context"
	"fmt"
	"os"
	"runtime"
	"strconv"
	"time"

	"github.com/tetratelabs/wazero"
	"github.com/tetratelabs/wazero/api"
)

func rss() int {
	b, _ := os.ReadFile("/proc/self/statm")
	var a, r int
	fmt.Sscanf(string(b), "%d %d", &a, &r)
	return r * 4 / 1024
}
func main() {
	if os.Args[1] == "tick" { runTick(); return }
	n, _ := strconv.Atoi(os.Args[1]); _ = n
	wasm, _ := os.ReadFile("/tmp/wasm-triage/b2.wasm")
	ctx := context.Background()
	cfg := wazero.NewRuntimeConfigCompiler().WithCloseOnContextDone(false)
	if len(os.Args) > 2 { cfg = wazero.NewRuntimeConfigInterpreter() }
	r := wazero.NewRuntimeWithConfig(ctx, cfg)
	t0 := time.Now()
	cm, err := r.CompileModule(ctx, wasm)
	if err != nil { panic(err) }
	fmt.Println("compile", time.Since(t0), "rss MB", rss())
	// stub every imported function
	byMod := map[string]wazero.HostModuleBuilder{}
	for _, f := range cm.ImportedFunctions() {
		m, name, _ := f.Import()
		b, ok := byMod[m]
		if !ok { b = r.NewHostModuleBuilder(m); byMod[m] = b }
		ps, rs := f.ParamTypes(), f.ResultTypes()
		b.NewFunctionBuilder().WithGoModuleFunction(api.GoModuleFunc(func(ctx context.Context, mod api.Module, st []uint64) {
			for i := range st { st[i] = 0 }
		}), ps, rs).Export(name)
	}
	for _, b := range byMod { if _, err := b.Instantiate(ctx); err != nil { panic(err) } }
	fmt.Println("imports", len(cm.ImportedFunctions()), "mems", len(cm.ExportedMemories()))
	mods := []api.Module{}
	t0 = time.Now()
	for i := 0; i < n; i++ {
		m, err := r.InstantiateModule(ctx, cm, wazero.NewModuleConfig().WithName(fmt.Sprint(i)).WithStartFunctions())
		if err != nil { panic(err) }
		// touch ~2.3MB at a spread of pages
		mem := m.Memory()
		for off := uint32(0x10000); off < 0x10000+2300*1024; off += 4096 { mem.WriteByte(off, 1) }
		mods = append(mods, m)
	}
	runtime.GC()
	fmt.Println(n, "instances in", time.Since(t0), "rss MB", rss(), "mem pages", mods[0].Memory().Size()/65536)
}
