package match

import (
	"testing"

	"dw1horizon/online/proto"
)

type fakeRef struct {
	sum   uint32
	endAt int
	steps int
	win   int
}

func (r *fakeRef) Step(p []uint32) (bool, error) {
	r.steps++
	for _, v := range p {
		r.sum = r.sum*31 + v
	}
	return r.endAt > 0 && r.steps >= r.endAt, nil
}
func (r *fakeRef) Hash() uint32 { return r.sum }
func (r *fakeRef) Winner() int  { return r.win }

type rec struct{ got []proto.Frame }

func (r *rec) send(b []byte)     { f, _ := proto.Decode(b); r.got = append(r.got, f) }
func (r *rec) last() proto.Frame { return r.got[len(r.got)-1] }

func setup(cfg Config, ref Referee) (*Match, *rec, *rec) {
	a, b := &rec{}, &rec{}
	m := New(cfg, ref, []func([]byte){a.send, b.send})
	m.Start()
	return m, a, b
}

func result(f proto.Frame) (int, int) {
	r := &proto.Reader{B: f.Body}
	return int(r.U8()), int(r.U8())
}

func TestStartAndTicks(t *testing.T) {
	m, a, b := setup(Config{Seed: 0x12345678}, &fakeRef{})
	r := &proto.Reader{B: b.got[0].Body}
	if b.got[0].Type != proto.TMatchStart || r.U8() != 1 || r.U8() != 2 || r.U8() != 20 || r.U32() != 0x12345678 {
		t.Fatal("start")
	}
	m.Order(0, 0x40)
	m.Order(1, 0x80)
	m.Tick()
	r = &proto.Reader{B: a.last().Body}
	if a.last().Type != proto.TTick || r.U32() != 1 || r.U8() != 2 || r.U32() != 0x40 || r.U32() != 0x80 {
		t.Fatal("tick frame")
	}
	if len(a.got) != len(b.got) {
		t.Fatal("both clients get every tick")
	}
	m.Order(0, 0) // a late/changed order applies from the next tick, never to a closed one
	m.Tick()
	if (&proto.Reader{B: a.got[1].Body}).U32() != 1 || m.TickNumber() != 2 {
		t.Fatal("order of closed tick")
	}
}

func TestKO(t *testing.T) {
	m, a, _ := setup(Config{}, &fakeRef{endAt: 3, win: 1})
	for i := 0; i < 3; i++ {
		if m.Tick() != (i == 2) {
			t.Fatal("ends on the third tick", i)
		}
	}
	if w, why := result(a.last()); a.last().Type != proto.TResult || w != 1 || why != proto.ReasonKO {
		t.Fatal(w, why)
	}
	if !m.Tick() {
		t.Fatal("stays over")
	}
}

func TestTimeLimitDrawAndSurrender(t *testing.T) {
	m, a, _ := setup(Config{TimeLimitTicks: 5}, &fakeRef{win: -1})
	r := &proto.Reader{B: a.got[0].Body}
	r.U8()
	r.U8()
	r.U8()
	r.U32()
	if a.got[0].Type != proto.TMatchStart || r.U32() != 5 || r.Err != nil || len(a.got[0].Body) != 11 {
		t.Fatal("TMatchStart ends with the time limit in ticks", a.got[0])
	}
	for !m.Tick() {
	}
	if w, why := result(a.last()); w != 255 || why != proto.ReasonTimeLimit || m.TickNumber() != 5 {
		t.Fatal(w, why)
	}
	m, a, _ = setup(Config{}, &fakeRef{})
	m.Tick()
	m.Surrender(1)
	m.Tick()
	if w, why := result(a.last()); w != 0 || why != proto.ReasonSurrender {
		t.Fatal(w, why)
	}
}

func TestDisconnectGraceAndReconnect(t *testing.T) {
	m, a, b := setup(Config{DisconnectTicks: 3}, &fakeRef{})
	m.Order(1, 0x40)
	m.Tick()
	m.Disconnected(1)
	n := len(b.got)
	m.Tick()
	if len(b.got) != n {
		t.Fatal("a gone client gets nothing")
	}
	if (&proto.Reader{B: a.last().Body}).U32() != 2 {
		t.Fatal("a still plays")
	}
	r := &proto.Reader{B: a.last().Body}
	r.U32()
	r.U8()
	r.U32()
	if r.U32() != 0 {
		t.Fatal("a gone fighter's pad reads 0")
	}
	b2 := &rec{}
	m.Reconnected(1, b2.send)
	if b2.got[0].Type != proto.TMatchStart {
		t.Fatal("reconnect restarts the stream")
	}
	// the ticks kept are replayed in order (1 and 2), so the game can run the ones it missed
	if len(b2.got) != 3 || (&proto.Reader{B: b2.got[1].Body}).U32() != 1 || (&proto.Reader{B: b2.got[2].Body}).U32() != 2 {
		t.Fatal("replay", b2.got)
	}
	m.Tick()
	if len(b2.got) != 4 {
		t.Fatal("back in the stream")
	}
	m.Disconnected(1)
	for i := 0; i < 5; i++ {
		m.Tick()
	}
	if w, why := result(a.last()); w != 0 || why != proto.ReasonDisconnect {
		t.Fatal(w, why)
	}
}

func TestHashDesync(t *testing.T) {
	ref := &fakeRef{}
	m, a, b := setup(Config{}, ref)
	m.Order(0, 7)
	m.Tick()
	good := ref.Hash()
	m.Hash(0, 1, good)
	if a.last().Type != proto.TTick {
		t.Fatal("a matching hash says nothing")
	}
	m.Hash(1, 1, good+1)
	f := b.last()
	r := &proto.Reader{B: f.Body}
	if f.Type != proto.TDesync || r.U32() != 1 || r.U32() != good {
		t.Fatal("desync", f)
	}
	m.Hash(0, 99, 5) // a tick not known: ignored
}

type endRef struct {
	fakeRef
	why int
}

func (r *endRef) Reason() int       { return r.why }
func (r *endRef) StartHash() uint32 { return 99 }

// A fight from TStartMatch: TMatchStart carries it (101 bytes, the game's version 2), no tick closes before both
// games are ready, pads are masked, tick 0's hash is the referee's start state, and the clients' TEnd is checked.
func TestArenaReadyAndEnd(t *testing.T) {
	arena := make([]byte, proto.ArenaLen)
	arena[0], arena[1] = 0, 7
	ref := &endRef{fakeRef: fakeRef{sum: 99, endAt: 2, win: 1}, why: proto.ReasonTimeLimit}
	m, a, b := setup(Config{Arena: arena, ReadyTicks: 5}, ref)
	if f := a.got[0].Encode(); len(f) != 101 || f[4] != 0 || f[16] != 7 {
		t.Fatalf("start frame %d bytes", len(f))
	}
	m.Hash(0, 0, 98)
	if a.last().Type != proto.TDesync {
		t.Fatal("tick 0 is compared with the referee's start state")
	}
	m.Ready(0, 0, false)
	m.Order(1, 0xFFFFFFFF)
	if m.Tick() || m.TickNumber() != 0 || ref.steps != 0 {
		t.Fatal("a tick closed before both were ready")
	}
	m.Ready(1, 0, false)
	m.Tick()
	r := &proto.Reader{B: b.last().Body}
	if r.U32() != 1 || r.U8() != 2 || r.U32() != 0 || r.U32() != proto.PadMask {
		t.Fatal("pads masked")
	}
	m.End(0, 2, 1, proto.ReasonTimeLimit)
	if !m.Tick() {
		t.Fatal("the referee ended it")
	}
	if w, why := result(a.last()); w != 1 || why != proto.ReasonTimeLimit {
		t.Fatalf("result %d %d: the referee's own reason", w, why)
	}
	m.End(1, 2, 0, proto.ReasonTimeLimit)
	if m.EndMismatch != 1 {
		t.Fatalf("one client disagreed, counted %d", m.EndMismatch)
	}
}

// A fighter whose game never gets ready loses once ReadyTicks have gone.
func TestReadyTimeout(t *testing.T) {
	m, a, _ := setup(Config{Arena: make([]byte, proto.ArenaLen), ReadyTicks: 3}, &fakeRef{})
	m.Ready(1, 0, false)
	for i := 0; i < 3; i++ {
		if m.Tick() {
			t.Fatal("too early")
		}
	}
	m.Tick()
	if w, why := result(a.last()); a.last().Type != proto.TResult || w != 1 || why != proto.ReasonDisconnect {
		t.Fatalf("result %d %d", w, why)
	}
}

// With a referee stamp, a TReady with another stamp (or none) ends the match with ReasonVersion and no winner.
func TestReadyStamp(t *testing.T) {
	m, a, b := setup(Config{Arena: make([]byte, proto.ArenaLen), Stamp: 0x1234}, &fakeRef{})
	m.Ready(0, 0x1234, true)
	if m.Tick() {
		t.Fatal("the right stamp ended it")
	}
	m.Ready(1, 0x9999, true)
	if !m.Tick() {
		t.Fatal("another stamp did not end it")
	}
	for _, c := range []*rec{a, b} {
		if w, why := result(c.last()); w != 255 || why != proto.ReasonVersion {
			t.Fatalf("result %d %d", w, why)
		}
	}
	m2, _, _ := setup(Config{Arena: make([]byte, proto.ArenaLen), Stamp: 0x1234}, &fakeRef{})
	m2.Ready(0, 0, false)
	if !m2.Tick() {
		t.Fatal("a TReady without a stamp did not end it")
	}
}
