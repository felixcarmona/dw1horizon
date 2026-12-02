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
