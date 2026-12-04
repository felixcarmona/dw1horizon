package referee

import (
	"context"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// hostPads is tools/dev/playtest/online_host.lua's default pad schedule (padsFor): what both fighters pressed on the
// tick, in a run of online_battle.py.
func hostPads(tick int) (uint32, uint32) {
	var a, b uint32
	if tick%20 < 2 {
		a += 0x80
	}
	if tick%50 < 12 {
		a += [3]uint32{0x40, 0x10, 0x20}[(tick/50)%3]
	}
	if tick%90 == 30 {
		a += 0x2000
	} else if tick%90 == 60 {
		a += 0x8000
	}
	if tick%40 < 10 {
		b += [3]uint32{0x10, 0x20, 0x40}[(tick/40)%3]
	}
	if tick%25 < 2 {
		b += 0x80
	}
	return a, b
}

// A client's run of online_battle.py (DW_REFEREE_RUN: its client folder, with hashes.txt, host.log and client.json)
// against the module started from a game's tick 0 on the same arena (DW_REFEREE_DIR: b2p.wasm and start.img; with
// DW_REFEREE_SETUP=1, a tick 0 of another fight with the same screen, species and techniques, set up by Setup): the
// referee's hash must be the game's on every tick, and it must end the fight on the game's tick with the game's TEnd.
// Skipped without them.
func TestOnlineFightIsTheGames(t *testing.T) {
	dir, run := os.Getenv("DW_REFEREE_DIR"), os.Getenv("DW_REFEREE_RUN")
	if dir == "" || run == "" {
		t.Skip("DW_REFEREE_DIR, DW_REFEREE_RUN not set")
	}
	wasm, err := os.ReadFile(filepath.Join(dir, "b2p.wasm"))
	if err != nil {
		t.Fatal(err)
	}
	img, err := os.ReadFile(filepath.Join(dir, "start.img"))
	if err != nil {
		t.Fatal(err)
	}
	var cl struct {
		Match string   `json:"match"`
		End   []string `json:"end"`
	}
	b, err := os.ReadFile(filepath.Join(run, "client.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(b, &cl); err != nil {
		t.Fatal(err)
	}
	match, _ := hex.DecodeString(cl.Match)
	seed, limit := binary.BigEndian.Uint32(match[7:]), int(binary.BigEndian.Uint32(match[11:]))
	if s := os.Getenv("DW_REFEREE_SEED"); s != "" { // the host's seed when it differs from the frame's
		fmt.Sscanf(s, "%v", &seed)
	}
	b, err = os.ReadFile(filepath.Join(run, "hashes.txt"))
	if err != nil {
		t.Fatal(err)
	}
	want := map[int]uint32{}
	last := 0
	for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
		var k int
		var h uint32
		if _, err := fmt.Sscanf(l, "hash %d %x", &k, &h); err == nil {
			want[k] = h
			last = max(last, k)
		}
	}
	ctx := context.Background()
	m, err := Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer m.Close(ctx)
	// DW_REFEREE_DISC: the disc sectors its set-up reads (a package's disc.sectors, or a whole .bin image); with
	// DW_REFEREE_READS=FILE every read is written there ("LBA SECTORS" lines, make_kits.py's survey)
	if p := os.Getenv("DW_REFEREE_DISC"); p != "" {
		b, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		d := DiscImage(b)
		if !strings.HasSuffix(p, ".bin") {
			if d, err = ParseDisc(b); err != nil {
				t.Fatal(err)
			}
		}
		m.SetDisc(d)
		defer func() {
			if n := m.Misses(); n != 0 {
				t.Errorf("%d sectors read that the disc sectors do not hold", n)
			}
		}()
	}
	if p := os.Getenv("DW_REFEREE_READS"); p != "" {
		w, err := os.Create(p)
		if err != nil {
			t.Fatal(err)
		}
		defer w.Close()
		m.ReadLog(func(lba, n uint32) { fmt.Fprintf(w, "%d %d\n", lba, n) })
	}
	f, err := m.NewFight(ctx, img)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if os.Getenv("DW_REFEREE_SETUP") != "" { // start.img is another fight's tick 0 (a kit): set this run's fight up on it
		if err := f.Setup(match[15:]); err != nil {
			t.Fatal(err)
		}
	}
	f.Start(seed, limit)
	if at, file, ok := strings.Cut(os.Getenv("DW_REFEREE_MEM"), ":"); ok && at == "0" { // its memory as set up
		os.WriteFile(file, f.Read(0x80000000, 16<<20), 0o644)
	}
	if f.StartHash() != want[0] {
		if d := os.Getenv("DW_REFEREE_DUMP"); d != "" { // the referee's tick 0 image (the game's is the run's image0.bin)
			os.WriteFile(d, f.Image(0), 0o644)
		}
		t.Fatalf("tick 0: referee %08x, game %08x", f.StartHash(), want[0])
	}
	same, memAt, memFile := 0, -1, ""
	if s := os.Getenv("DW_REFEREE_MEM"); s != "" {
		at, file, _ := strings.Cut(s, ":")
		fmt.Sscanf(at, "%d", &memAt)
		memFile = file
	}
	for k := 1; ; k++ {
		a, b := hostPads(k)
		done, err := f.Step([]uint32{a, b})
		if err != nil {
			if memFile != "" { // the memory as the trap left it
				os.WriteFile(memFile, f.Read(0x80000000, 16<<20), 0o644)
			}
			t.Fatalf("tick %d: %v", k, err)
		}
		if k == memAt { // DW_REFEREE_MEM=TICK:FILE: the module's memory from 0x80000000 (16 MB: the game's RAM, then its globals)
			os.WriteFile(memFile, f.Read(0x80000000, 16<<20), 0o644)
		}
		if g, ok := want[k]; ok && g != f.Hash() {
			if d := os.Getenv("DW_REFEREE_DUMP"); d != "" { // the referee's images of the last 64 ticks, slot = tick & 63
				var all []byte
				for i := 0; i < 64; i++ {
					all = append(all, f.Image(i)...)
					all = append(all, make([]byte, 0x800-len(f.Image(i)))...)
				}
				os.WriteFile(d, all, 0o644)
			}
			t.Fatalf("tick %d: referee %08x, game %08x (%d ticks the same before)", k, f.Hash(), g, same)
		}
		same++
		if done {
			if k != last {
				t.Fatalf("the referee ended after tick %d, the game after %d", k, last)
			}
			break
		}
		if k > last {
			t.Fatalf("the game ended after tick %d, the referee runs on", last)
		}
	}
	got := []string{}
	for _, e := range f.Ends {
		got = append(got, fmt.Sprintf("end %d winner %d reason %d", e[0], e[1], e[2]))
	}
	if strings.Join(got, ",") != strings.Join(cl.End, ",") {
		t.Fatalf("TEnd: referee %v, game %v", got, cl.End)
	}
	t.Logf("%d ticks identical to the game's, %v, winner %d reason %d", same, got, f.Winner(), f.Reason())
}

// make_kits.py's list of online partners: every species the module's set-up takes (Fight.Partner), on a kit
// (DW_REFEREE_DIR: b2p.wasm, start.img; DW_REFEREE_DISC as above), written to DW_REFEREE_PARTNERS as JSON
// [{"species": N, "moves": [animation, ...]}, ...]. Skipped without them.
func TestListPartners(t *testing.T) {
	dir, out := os.Getenv("DW_REFEREE_DIR"), os.Getenv("DW_REFEREE_PARTNERS")
	if dir == "" || out == "" {
		t.Skip("DW_REFEREE_DIR, DW_REFEREE_PARTNERS not set")
	}
	wasm, err := os.ReadFile(filepath.Join(dir, "b2p.wasm"))
	if err != nil {
		t.Fatal(err)
	}
	img, err := os.ReadFile(filepath.Join(dir, "start.img"))
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	m, err := Load(ctx, wasm)
	if err != nil {
		t.Fatal(err)
	}
	defer m.Close(ctx)
	if p := os.Getenv("DW_REFEREE_DISC"); p != "" {
		b, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		d := DiscImage(b)
		if !strings.HasSuffix(p, ".bin") {
			if d, err = ParseDisc(b); err != nil {
				t.Fatal(err)
			}
		}
		m.SetDisc(d)
	}
	f, err := m.NewFight(ctx, img)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	type partner struct {
		Species int   `json:"species"`
		Moves   []int `json:"moves"`
	}
	list := []partner{}
	for s := 0; s < 1024; s++ {
		mask, err := f.Partner(s)
		if err != nil {
			t.Fatalf("species %d: %v", s, err)
		}
		if mask < 0 {
			continue
		}
		p := partner{Species: s, Moves: []int{}}
		for i := 0; i < 16; i++ {
			if mask&(1<<i) != 0 {
				p.Moves = append(p.Moves, 0x2e+i)
			}
		}
		list = append(list, p)
	}
	// DW_REFEREE_ARENA (the kit's own fight, hex): every partner is dressed in, with each of its techniques, on a
	// fresh copy of the kit as the server sets a fight up (fighter 0 and 1 alike); one that cannot be is left out and
	// named (the exceptions). With DW_REFEREE_READS every disc read is logged: the sectors a package must hold.
	if a := os.Getenv("DW_REFEREE_ARENA"); a != "" {
		arena, _ := hex.DecodeString(a)
		if len(arena) != arenaLen {
			t.Fatalf("DW_REFEREE_ARENA: %d bytes", len(arena))
		}
		if p := os.Getenv("DW_REFEREE_READS"); p != "" {
			w, err := os.Create(p)
			if err != nil {
				t.Fatal(err)
			}
			defer w.Close()
			m.ReadLog(func(lba, n uint32) { fmt.Fprintf(w, "%d %d\n", lba, n) })
		}
		kept := list[:0]
		for _, p := range list {
			var why error
			for c := 0; c == 0 || c*4 < len(p.Moves); c++ {
				fa := append([]byte(nil), arena...)
				for i := 0; i < 2; i++ {
					r := fa[6+40*i:]
					binary.BigEndian.PutUint16(r, uint16(p.Species))
					for j := 0; j < 4; j++ {
						r[30+j] = 0xff
						if k := (c*4 + j + i) % max(len(p.Moves), 1); c*4+j < len(p.Moves) && len(p.Moves) > 0 {
							r[30+j] = byte(p.Moves[k])
						}
					}
				}
				g, err := m.NewFight(ctx, img)
				if err != nil {
					t.Fatal(err)
				}
				if err := g.Setup(fa); err != nil {
					why = err
				}
				g.Close()
				if why != nil {
					break
				}
			}
			if why != nil {
				t.Logf("species %d: not dressed: %v", p.Species, why)
				continue
			}
			kept = append(kept, p)
		}
		list = kept
		if n := m.Misses(); n != 0 {
			t.Errorf("%d sectors read that the disc sectors do not hold", n)
		}
	}
	b, _ := json.MarshalIndent(list, "", " ")
	if err := os.WriteFile(out, b, 0o644); err != nil {
		t.Fatal(err)
	}
	t.Logf("%d partners", len(list))
}
