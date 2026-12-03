package main

import (
	"context"
	"encoding/binary"
	"fmt"
	"os"
	"strconv"
	"sync"
	"time"

	"github.com/tetratelabs/wazero"
	"github.com/tetratelabs/wazero/api"
)

func runTick() {
	n, _ := strconv.Atoi(os.Args[2])
	wasm, _ := os.ReadFile("/tmp/wasm-triage/b2p.wasm")
	img, _ := os.ReadFile("/tmp/wasm-triage/b2p.img")
	ctx := context.Background()
	r := wazero.NewRuntimeWithConfig(ctx, wazero.NewRuntimeConfigCompiler())
	cm, err := r.CompileModule(ctx, wasm)
	if err != nil { panic(err) }
	byMod := map[string]wazero.HostModuleBuilder{}
	for _, f := range cm.ImportedFunctions() {
		m, name, _ := f.Import()
		b, ok := byMod[m]
		if !ok { b = r.NewHostModuleBuilder(m); byMod[m] = b }
		name2 := name
		b.NewFunctionBuilder().WithGoModuleFunction(api.GoModuleFunc(func(ctx context.Context, mod api.Module, st []uint64) {
			switch name2 {
			case "bzero":
				mod.Memory().Write(uint32(st[0]), make([]byte, uint32(st[1])))
			default:
				for i := range st { st[i] = 0 }
			}
		}), f.ParamTypes(), f.ResultTypes()).Export(name)
	}
	for _, b := range byMod { if _, err := b.Instantiate(ctx); err != nil { panic(err) } }
	var wg sync.WaitGroup
	games := 1
	if len(os.Args) > 3 { games, _ = strconv.Atoi(os.Args[3]) }
	t0 := time.Now()
	res := make([]string, games)
	for g := 0; g < games; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			m, err := r.InstantiateModule(ctx, cm, wazero.NewModuleConfig().WithName(fmt.Sprint(g)).WithStartFunctions())
			if err != nil { panic(err) }
			mem := m.Memory()
			for o := 0; o < len(img); o += 4100 {
				off := binary.LittleEndian.Uint32(img[o:])
				mem.Write(off, img[o+4:o+4100])
			}
			m.ExportedFunction("hw_gte_init").Call(ctx)
			post, fin, tick := m.ExportedFunction("hw_post"), m.ExportedFunction("hw_finished"), m.ExportedFunction("hw_tick")
			k := 0; tt := time.Now()
			for k = 1; k <= n; k++ {
				post.Call(ctx)
				f, _ := fin.Call(ctx)
				if f[0] != 0 { break }
				tick.Call(ctx)
			}
			res[g] = fmt.Sprint("finished at ", k, " ticks ", time.Since(tt), " per tick ", time.Since(tt)/time.Duration(k))
		}(g)
	}
	wg.Wait()
	d := time.Since(t0)
	fmt.Println(res[0], "| games", games, "wall", d, "rss MB", rss())
}
