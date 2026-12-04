// Package referee runs the battle module (the game's own combat code built to
// WebAssembly) so the server can step a fight with the same orders as the clients.
//
// A Module is compiled once and shared; every fight has its own module instance and memory.
// The start state is a page image (4 KB records: u32 offset, 4096 bytes), see
// tools/online/wasm_triage/online_image.mjs: the memory of a game held at tick 0 of an online
// fight on the same arena, moved to the module's addresses. A Fight runs the game's own online
// loop (battle_main.c, BTL_onlineRef*): the same state image, hash, TEnd and decision as the clients.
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
	rt     wazero.Runtime
	cm     wazero.CompiledModule
	disc   *Disc
	misses atomic.Uint64
	reads  func(lba, n uint32) // ReadLog
}

// ReadLog has every disc read of the module's fights reported (make_kits.py's survey); set it before the first fight.
func (m *Module) ReadLog(f func(lba, sectors uint32)) { m.reads = f }

// SetDisc gives the module the disc sectors its fights read (hw_cd_read: the models and effects a fight is dressed in,
// Fight.Setup). Set it before the first fight; it is shared, read only, by all of them.
func (m *Module) SetDisc(d *Disc) { m.disc = d }

// Misses counts the sectors fights asked for that the disc sectors do not hold (read as zeros).
func (m *Module) Misses() uint64 { return m.misses.Load() }

// Load compiles the module and gives every import the harness needs: hw_cd_read reads the disc sectors (SetDisc).
// Imports the battle does not need return 0.
func Load(ctx context.Context, wasm []byte) (*Module, error) {
	rt := wazero.NewRuntimeWithConfig(ctx, wazero.NewRuntimeConfigCompiler())
	cm, err := rt.CompileModule(ctx, wasm)
	if err != nil {
		return nil, err
	}
	mo := &Module{rt: rt, cm: cm}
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
			if n == "hw_cd_read" { // (dest, first sector, sectors)
				dest, lba, k := uint32(st[0]), uint32(st[1]), uint32(st[2])
				if mo.reads != nil {
					mo.reads(lba, k)
				}
				for i := uint32(0); i < k; i++ {
					b := mo.disc.Sector(lba + i)
					if b == nil {
						mo.misses.Add(1)
						b = make([]byte, 2048)
					}
					m.Memory().Write(dest+i*2048, b)
				}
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
	return mo, nil
}

func (m *Module) Close(ctx context.Context) error { return m.rt.Close(ctx) }

// Stamp is the module's battle stamp (BTL_onlineStamp: the build's hash of the combat code, the one the games send in
// TReady); 0 for a module built before the stamp.
func (m *Module) Stamp(ctx context.Context) (uint32, error) {
	mod, err := m.rt.InstantiateModule(experimental.WithMemoryAllocator(ctx, memAlloc), m.cm, wazero.NewModuleConfig().WithName(fmt.Sprint("stamp", seq.Add(1))).WithStartFunctions())
	if err != nil {
		return 0, err
	}
	defer mod.Close(ctx)
	f := mod.ExportedFunction("BTL_onlineStamp")
	if f == nil {
		return 0, nil
	}
	r, err := f.Call(ctx)
	if err != nil {
		return 0, err
	}
	return uint32(r[0]), nil
}

var seq atomic.Uint64 // module instance names (fights start from many goroutines)

// instance makes a module instance with the image written into its memory and the GTE set up.
func (m *Module) instance(ctx context.Context, img []byte) (api.Module, error) {
	mod, err := m.rt.InstantiateModule(experimental.WithMemoryAllocator(ctx, memAlloc), m.cm, wazero.NewModuleConfig().WithName(fmt.Sprint("game", seq.Add(1))).WithStartFunctions())
	if err != nil {
		return nil, err
	}
	mem := mod.Memory()
	for o := 0; o+4100 <= len(img); o += 4100 {
		if !mem.Write(binary.LittleEndian.Uint32(img[o:]), img[o+4:o+4100]) {
			mod.Close(ctx)
			return nil, fmt.Errorf("image page %d outside memory", o/4100)
		}
	}
	if _, err := mod.ExportedFunction("hw_gte_init").Call(ctx); err != nil {
		mod.Close(ctx)
		return nil, err
	}
	return mod, nil
}

// Game is the first spike's harness (hw_tick/hw_post): an offline fight from a snapshot taken in the middle of a
// tick, one pad (the partner's). Kept for that spike's test; the server uses Fight.
type Game struct {
	mod                api.Module
	post, finished, tk api.Function
	pad                uint32
	posted             bool
	Tick               int
	Done               bool
}

// New starts a spike fight from a page image.
func (m *Module) New(ctx context.Context, img []byte) (*Game, error) {
	mod, err := m.instance(ctx, img)
	if err != nil {
		return nil, err
	}
	g := mod.ExportedGlobal("hw_pad")
	if g == nil {
		mod.Close(ctx)
		return nil, fmt.Errorf("module has no hw_pad")
	}
	return &Game{mod: mod, post: mod.ExportedFunction("hw_post"), finished: mod.ExportedFunction("hw_finished"),
		tk: mod.ExportedFunction("hw_tick"), pad: uint32(g.Get())}, nil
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

// The game's mailbox (include/dw/online.h) in the module's memory: the module's online code sends THash and TEnd
// into its out ring as the game does.
const (
	mailbox   = 0x80700000
	ringSize  = 1024
	outHead   = mailbox + 12
	outRing   = mailbox + 28
	image0    = 0x80710000 // the canonical state image of tick 0 (slot 0)
	lastMatch = 0x80708040 // OL_LAST (battle_main.c): the last TMatchStart taken
	arenaLen  = 86         // proto.ArenaLen
	imageLen  = 1800

	frameHash = 7
	frameEnd  = 9
)

// Fight is one online fight in the module, a match.Referee: each Step is one tick of the game's online loop with
// both fighters' pads; Hash is the game's own state hash of that tick; the fight ends where the game's loop ends
// (a KO plus the faint's ticks, or the tick limit), with the game's winner and reason.
type Fight struct {
	Ctx   context.Context
	mod   api.Module
	tick  api.Function
	res   api.Function
	seed  api.Function
	start uint32
	last  uint32
	win   int
	why   int
	done  bool
	err   error
	// Ticks: ticks run; Ends: the TEnd frames the module sent (tick, winner, reason)
	Ticks int
	Ends  [][3]int
}

// NewFight starts a fight from a start image; until Start, it has the seed and tick limit of the game the image was
// taken from.
func (m *Module) NewFight(ctx context.Context, img []byte) (*Fight, error) {
	mod, err := m.instance(ctx, img)
	if err != nil {
		return nil, err
	}
	f := &Fight{Ctx: ctx, mod: mod, tick: mod.ExportedFunction("hw_ol_tick"), res: mod.ExportedFunction("BTL_onlineRefResult"),
		seed: mod.ExportedFunction("BTL_onlineRefSeed"), win: -1, why: -1}
	if f.tick == nil || f.res == nil || f.seed == nil {
		mod.Close(ctx)
		return nil, fmt.Errorf("module has no online fight (hw_ol_tick, BTL_onlineRef*)")
	}
	mem := mod.Memory()
	for a := uint32(outHead); a < outRing; a += 4 { // the rings as the host leaves them: empty
		mem.WriteUint32Le(a, 0)
	}
	b, _ := mem.Read(image0, imageLen)
	f.start = StateHash(b)
	f.last = f.start
	return f, nil
}

// Start sets the match's seed and tick limit (match.Starter); tick 0 is hashed again with them, as the game does.
func (f *Fight) Start(seed uint32, limitTicks int) {
	if _, err := f.seed.Call(f.Ctx, uint64(seed), uint64(uint32(limitTicks))); err != nil {
		f.err = err
		return
	}
	f.drain()
	f.start = f.last
}

// Setup sets up the fight of an arena (TStartMatch's fight, the last 86 bytes of TMatchStart) on the start state of
// another fight on the same screen (a kit: KitKey). The module takes it as the game takes TMatchStart
// (BTL_onlineRefSetup: BTL_onlineStart, which dresses both fighters in the match's species and techniques, what
// BTL_initializeCombat takes from the stats, BTL_onlineBegin), so species, techniques, stats, places and the arena box
// are the arena's; Start then sets the seed and tick limit and hashes tick 0 again.
func (f *Fight) Setup(arena []byte) error {
	fn := f.mod.ExportedFunction("BTL_onlineRefSetup")
	if fn == nil {
		return fmt.Errorf("module has no BTL_onlineRefSetup")
	}
	if len(arena) != arenaLen {
		return fmt.Errorf("arena of %d bytes, not %d", len(arena), arenaLen)
	}
	// TMatchStart version 2 as the server sends it to fighter 0 (seed and limit come with Start)
	frame := append([]byte{1, 70, 0, 0, 0, 2, 20, 0, 0, 0, 0, 0, 0, 0, 0}, arena...)
	mem := f.mod.Memory()
	// the host's part of the mailbox (include/dw/online.h): header, then the frame alone in the in ring
	mem.WriteUint32Le(mailbox, 0x4E4F5A48)
	mem.WriteUint32Le(mailbox+4, 1)
	mem.WriteUint32Le(mailbox+8, 2) // OQ_HOST_LINK
	mem.WriteUint32Le(lastMatch, 0) // OL_LAST: no match taken before
	in := uint32(outRing + ringSize)
	mem.WriteUint16Le(in, uint16(len(frame)))
	mem.Write(in+2, frame)
	mem.WriteUint32Le(mailbox+20, uint32(2+len(frame)))
	mem.WriteUint32Le(mailbox+24, 0)
	r, err := fn.Call(f.Ctx)
	if err != nil {
		return err
	}
	if uint32(r[0]) != 1 {
		return fmt.Errorf("the start state is not this arena's screen and species (BTL_onlineRefSetup %d)", int32(r[0]))
	}
	f.drain()
	f.start = f.last
	return nil
}

// KitKey names the start state an arena can be set up on (Setup): the FNV-1a of its screen (arena bytes 0-1). Any
// fight on the screen will do: the set-up dresses it in the match's partners and techniques (online_dress.c), whose
// models and effects the module reads from the disc sectors (SetDisc).
func KitKey(arena []byte) uint32 {
	if len(arena) != arenaLen {
		return 0
	}
	return StateHash(arena[0:2])
}

// StartHash is tick 0's hash (match.StartHasher).
func (f *Fight) StartHash() uint32 { return f.start }

func (f *Fight) Step(pads []uint32) (bool, error) {
	if f.err != nil {
		return true, f.err
	}
	if f.done {
		return true, nil
	}
	var p [2]uint32
	copy(p[:], pads)
	r, err := f.tick.Call(f.Ctx, uint64(p[0]), uint64(p[1]))
	if err != nil {
		f.err = err
		return true, err
	}
	if uint32(r[0]) == 0 {
		f.done = true
		return true, nil
	}
	f.Ticks++
	f.drain()
	r, err = f.res.Call(f.Ctx)
	if err != nil {
		f.err = err
		return true, err
	}
	if v := int32(r[0]); v >= 0 {
		f.done, f.win, f.why = true, int(v>>8), int(v&255)
	}
	return f.done, nil
}

// drain reads the frames the module sent: THash sets the last hash, TEnd is kept.
func (f *Fight) drain() {
	mem := f.mod.Memory()
	h, _ := mem.ReadUint32Le(outHead)
	t, _ := mem.ReadUint32Le(outHead + 4)
	ring, _ := mem.Read(outRing, ringSize)
	at := func(i uint32) byte { return ring[i%ringSize] }
	for h < ringSize && t < ringSize && t != h {
		n := uint32(at(t)) | uint32(at(t+1))<<8
		fr := make([]byte, n)
		for i := range fr {
			fr[i] = at(t + 2 + uint32(i))
		}
		t = (t + 2 + n) % ringSize
		if n >= 12 && fr[0] == 1 && fr[1] == frameHash {
			f.last = binary.BigEndian.Uint32(fr[8:])
		} else if n >= 10 && fr[0] == 1 && fr[1] == frameEnd {
			f.Ends = append(f.Ends, [3]int{int(binary.BigEndian.Uint32(fr[4:])), int(fr[8]), int(fr[9])})
		}
	}
	mem.WriteUint32Le(outHead+4, t)
}

func (f *Fight) Hash() uint32 { return f.last }

// Read copies n bytes of the module's memory at a game address (a debugging aid: tools compare it with a game's RAM).
func (f *Fight) Read(addr, n uint32) []byte {
	b, _ := f.mod.Memory().Read(addr, n)
	return append([]byte(nil), b...)
}

// Image is the canonical state the module wrote for a tick of the last 64 (the game's layout, for a desync's diff).
func (f *Fight) Image(tick int) []byte {
	b, _ := f.mod.Memory().Read(image0+uint32(tick&63)*0x800, imageLen)
	return append([]byte(nil), b...)
}

// Winner is the game's decision: fighter 0 or 1, -1 for a draw or while the fight runs.
func (f *Fight) Winner() int {
	if f.win == 255 {
		return -1
	}
	return f.win
}

// Reason is the game's TEnd reason (proto.ReasonKO or ReasonTimeLimit), -1 while the fight runs.
func (f *Fight) Reason() int { return f.why }

// Close frees the fight's module instance (the hub calls it when the match ends).
func (f *Fight) Close() { f.mod.Close(f.Ctx) }

// Partner says whether species t can fight online in this build, as the games' own set-up decides (online_dress.c,
// olDressPartner): -1 not, else the techniques it can bring (bit i: animation 0x2e + i). make_kits.py lists the
// package's partners with it.
func (f *Fight) Partner(t int) (int32, error) {
	fn := f.mod.ExportedFunction("olDressPartner")
	if fn == nil {
		return 0, fmt.Errorf("module has no olDressPartner")
	}
	r, err := fn.Call(f.Ctx, uint64(uint32(t)))
	if err != nil {
		return 0, err
	}
	return int32(uint32(r[0])), nil
}
