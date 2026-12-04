package hub

import (
	"errors"
	"os"
	"path/filepath"

	"sync"
	"testing"
	"time"

	"dw1horizon/online/match"
	"dw1horizon/online/proto"
)

type client struct {
	s   *Session
	mu  sync.Mutex
	got []proto.Frame
}

func (c *client) snapshot() []proto.Frame {
	c.mu.Lock()
	defer c.mu.Unlock()
	return append([]proto.Frame(nil), c.got...)
}

func (h *Hub) client() *client {
	c := &client{}
	c.s = h.NewSession(func(b []byte) { f, _ := proto.Decode(b); c.mu.Lock(); c.got = append(c.got, f); c.mu.Unlock() })
	return c
}

func (c *client) send(t uint8, req uint16, w *proto.Writer) bool {
	return c.s.Handle(proto.Frame{Type: t, Req: req, Body: w.B}.Encode())
}

func (c *client) last() proto.Frame { return c.got[len(c.got)-1] }

func hello(c *client, ver string, key byte) bool {
	k := make([]byte, 16)
	k[0] = key
	return c.send(proto.THello, 1, (&proto.Writer{}).Str(ver).Bytes(k))
}

func TestVersionGate(t *testing.T) {
	h := New(Config{MinVersion: "0.0.11"})
	for v, ok := range map[string]bool{"0.0.11": true, "v0.0.12": true, "0.1.0": true, "0.0.10": false, "dev": false, "x": false} {
		c := h.client()
		if hello(c, v, 1) != ok {
			t.Errorf("%s: want %v", v, ok)
		}
		if !ok && v != "x" && c.last().Type != proto.TReject {
			t.Errorf("%s: no reject", v)
		}
	}
	// a development build: "dev" (emulator host), "DEV" (Horizon Play built without a version), "x.y.z-dev..."
	for _, v := range []string{"dev", "DEV", "0.0.12-dev.3"} {
		if !hello(New(Config{MinVersion: "1.0.0", AllowDev: true}).client(), v, 1) {
			t.Errorf("staging must accept %s", v)
		}
		if hello(New(Config{MinVersion: "1.0.0"}).client(), v, 1) {
			t.Errorf("production must refuse %s", v)
		}
	}
}

func TestRoomExpiryCapAndKillSwitch(t *testing.T) {
	now := time.Unix(1000, 0)
	closed := false
	h := New(Config{MaxRooms: 2, RoomTTL: time.Minute, Now: func() time.Time { return now }, Closed: func() bool { return closed }})
	a, b, c := h.client(), h.client(), h.client()
	hello(a, "1.0.0", 1)
	hello(b, "1.0.0", 2)
	hello(c, "1.0.0", 3)
	a.send(proto.TCreateRoom, 1, &proto.Writer{})
	code := (&proto.Reader{B: a.got[len(a.got)-2].Body}).Str()
	b.send(proto.TCreateRoom, 1, &proto.Writer{})
	c.send(proto.TCreateRoom, 1, &proto.Writer{})
	if c.last().Type != proto.TError || c.last().Body[0] != proto.ErrTooMany {
		t.Fatal("room cap", c.last())
	}
	now = now.Add(59 * time.Second)
	if h.Expire() != 0 {
		t.Fatal("too early")
	}
	now = now.Add(2 * time.Second)
	if n := h.Expire(); n != 2 || h.Rooms() != 0 || h.Stats().Expired != 2 {
		t.Fatal("expired", n, h.Rooms())
	}
	if a.last().Type != proto.TLeftRoom || a.last().Req != 0 {
		t.Fatal("a is told its room closed", a.last())
	}
	c.send(proto.TJoinRoom, 2, (&proto.Writer{}).Str(code))
	if c.last().Body[0] != proto.ErrNoRoom {
		t.Fatal("an expired code is gone")
	}
	a.send(proto.TCreateRoom, 3, &proto.Writer{}) // a can make a new room: it is no longer in one
	if a.got[len(a.got)-2].Type != proto.TRoomCreated {
		t.Fatal("new room after expiry")
	}
	closed = true
	b.send(proto.TCreateRoom, 4, &proto.Writer{})
	if b.last().Body[0] != proto.ErrClosed {
		t.Fatal("kill switch: no new rooms")
	}
}

func TestDefaultTimeLimit(t *testing.T) {
	clk, c := manual()
	h := New(Config{Clock: clk, TimeLimit: 2 * time.Second, NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: 5}, &stubRef{endAt: 1000}, nil
	}})
	a, b := pair(h)
	a.send(proto.TStartMatch, 3, &proto.Writer{})
	r := &proto.Reader{B: b.wait(t, proto.TMatchStart).Body}
	r.U8()
	r.U8()
	if tps := r.U8(); tps != 5 {
		t.Fatal("tps", tps)
	}
	r.U32()
	if lim := r.U32(); lim != 10 {
		t.Fatal("2 s at 5 ticks/s is 10 ticks", lim)
	}
	for i := 0; i < 10; i++ {
		c <- time.Now()
	}
	res := b.wait(t, proto.TResult)
	if res.Body[1] != proto.ReasonTimeLimit {
		t.Fatal(res.Body)
	}
}

// The hub's real clock runs at the match's own rate.
func TestRealClockRate(t *testing.T) {
	for _, tps := range []int{10, 50} {
		h := New(Config{NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
			return match.Config{TicksPerSecond: tps, TimeLimitTicks: tps / 2}, &stubRef{endAt: 1000}, nil
		}})
		a, b := pair(h)
		t0 := time.Now()
		a.send(proto.TStartMatch, 3, &proto.Writer{})
		for i := 0; i < 400; i++ {
			done := false
			for _, f := range b.snapshot() {
				done = done || f.Type == proto.TResult
			}
			if done {
				break
			}
			time.Sleep(5 * time.Millisecond)
		}
		// half a second's worth of ticks at either rate: about 500 ms
		if d := time.Since(t0); d < 400*time.Millisecond || d > 900*time.Millisecond {
			t.Errorf("%d ticks/s: %d ticks took %v", tps, tps/2, d)
		}
	}
}

func TestRoomFlow(t *testing.T) {
	h := New(Config{})
	a, b, c := h.client(), h.client(), h.client()
	hello(a, "1.0.0", 1)
	hello(b, "1.0.0", 2)
	hello(c, "1.0.0", 3)
	if a.s.ID() == b.s.ID() || a.s.ID() == "" {
		t.Fatal("ids")
	}
	a.send(proto.TCreateRoom, 7, &proto.Writer{})
	created := a.got[len(a.got)-2]
	if created.Type != proto.TRoomCreated || created.Req != 7 {
		t.Fatal(created)
	}
	code := (&proto.Reader{B: created.Body}).Str()
	b.send(proto.TJoinRoom, 9, (&proto.Writer{}).Str(lower(code)))
	st := b.last()
	if st.Type != proto.TRoomState || st.Req != 9 {
		t.Fatal(st)
	}
	r := &proto.Reader{B: st.Body}
	if r.Str() != code || r.U8() != 2 || r.Str() != a.s.ID() || r.Str() != b.s.ID() {
		t.Fatal("members")
	}
	if ev := a.last(); ev.Type != proto.TRoomState || ev.Req != 0 {
		t.Fatal("a must get the event", ev)
	}
	c.send(proto.TJoinRoom, 3, (&proto.Writer{}).Str(code))
	if c.last().Type != proto.TError || c.last().Body[0] != proto.ErrRoomFull {
		t.Fatal("full")
	}
	c.send(proto.TJoinRoom, 4, (&proto.Writer{}).Str("ZZZZZ"))
	if c.last().Body[0] != proto.ErrNoRoom {
		t.Fatal("no room")
	}
	// the game's keyboard has every key; a code with one the server never makes (0 O 1 I L) finds no room
	c.send(proto.TJoinRoom, 5, (&proto.Writer{}).Str("O0I1L"))
	if c.last().Type != proto.TError || c.last().Body[0] != proto.ErrNoRoom {
		t.Fatal("a look-alike code must find no room")
	}
	b.s.Leave()
	if r := (&proto.Reader{B: a.last().Body}); r.Str() != code || r.U8() != 1 {
		t.Fatal("a sees b leave")
	}
	a.s.Leave()
	if h.Rooms() != 0 {
		t.Fatal("empty room must go")
	}
}

func TestNoHello(t *testing.T) {
	c := New(Config{}).client()
	if c.send(proto.TCreateRoom, 1, &proto.Writer{}) {
		t.Fatal("must close")
	}
}

func lower(s string) string {
	b := []byte(s)
	for i := range b {
		if b[i] >= 'A' && b[i] <= 'Z' {
			b[i] += 32
		}
	}
	return string(b)
}

// A room's map (TCreateRoom's optional screen): refused when the package has no kit on it, told to both members, and
// a fight on another screen does not start.
func TestRoomMap(t *testing.T) {
	h := New(Config{HasMap: func(s int) bool { return s == 0 || s == 11 }, NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: 5}, &stubRef{endAt: 1000}, nil
	}})
	a, b := h.client(), h.client()
	hello(a, "1.0.0", 1)
	hello(b, "1.0.0", 2)
	a.send(proto.TCreateRoom, 2, (&proto.Writer{}).U16(3))
	if a.last().Type != proto.TError || a.last().Body[0] != proto.ErrNoMap {
		t.Fatal("a map with no kit", a.last())
	}
	a.send(proto.TCreateRoom, 3, (&proto.Writer{}).U16(11))
	r := &proto.Reader{B: a.got[len(a.got)-2].Body}
	code := r.Str()
	if a.got[len(a.got)-2].Type != proto.TRoomCreated || r.U16() != 11 || r.Err != nil {
		t.Fatal("created with its map", a.got[len(a.got)-2])
	}
	b.send(proto.TJoinRoom, 4, (&proto.Writer{}).Str(code))
	r = &proto.Reader{B: b.last().Body}
	r.Str()
	for i, n := 0, int(r.U8()); i < n; i++ {
		r.Str()
	}
	if b.last().Type != proto.TRoomState || r.U16() != 11 || r.Err != nil || len(r.B) != 0 {
		t.Fatal("the joiner sees the map", b.last())
	}
	arena := make([]byte, proto.ArenaLen) // screen 0: not the room's
	a.send(proto.TStartMatch, 5, (&proto.Writer{B: arena}))
	if a.last().Type != proto.TError || a.last().Body[0] != proto.ErrNoMap {
		t.Fatal("a fight off the room's map", a.last())
	}
	arena[1] = 11
	a.send(proto.TStartMatch, 6, (&proto.Writer{B: arena}))
	b.wait(t, proto.TMatchStart)
}

// An older client sends TCreateRoom with no body: the room has no map, its replies carry none (the older layout), and a
// fight on any screen starts.
func TestRoomNoMap(t *testing.T) {
	h := New(Config{HasMap: func(s int) bool { return s == 0 }, NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: 5}, &stubRef{endAt: 1000}, nil
	}})
	a, b := h.client(), h.client()
	hello(a, "1.0.0", 1)
	hello(b, "1.0.0", 2)
	a.send(proto.TCreateRoom, 2, &proto.Writer{})
	created := a.got[len(a.got)-2]
	r := &proto.Reader{B: created.Body}
	code := r.Str()
	if created.Type != proto.TRoomCreated || r.Err != nil || len(r.B) != 0 {
		t.Fatal("created with no map", created)
	}
	b.send(proto.TJoinRoom, 3, (&proto.Writer{}).Str(code))
	r = &proto.Reader{B: b.last().Body}
	r.Str()
	for i, n := 0, int(r.U8()); i < n; i++ {
		r.Str()
	}
	if b.last().Type != proto.TRoomState || r.Err != nil || len(r.B) != 0 {
		t.Fatal("the room state carries no map", b.last())
	}
	arena := make([]byte, proto.ArenaLen)
	arena[1] = 36
	a.send(proto.TStartMatch, 4, (&proto.Writer{B: arena}))
	b.wait(t, proto.TMatchStart)
}

func TestMinVersionFile(t *testing.T) {
	f := filepath.Join(t.TempDir(), "min")
	h := New(Config{MinVersion: "0.0.12", MinVersionFile: f})
	again := func() { h.minRead = time.Time{} } // skip the 2 s read throttle
	if got := h.MinVersion(); got != "0.0.12" {
		t.Fatalf("no file: %q", got)
	}
	for content, want := range map[string]string{
		"0.0.13\n": "0.0.13", "v0.1.0": "0.1.0", "0.0.9": "0.0.12" /* never lowers the flag */, "junk": "0.0.12", "0.0.14-dev.1": "0.0.12",
	} {
		os.WriteFile(f, []byte(content), 0o644)
		again()
		if got := h.MinVersion(); got != want {
			t.Errorf("file %q: min %q, want %q", content, got, want)
		}
	}
	os.WriteFile(f, []byte("0.0.13"), 0o644)
	again()
	if hello(h.client(), "0.0.12", 1) {
		t.Error("0.0.12 must be refused once the file says 0.0.13")
	}
	if !hello(h.client(), "0.0.13", 1) {
		t.Error("0.0.13 must play")
	}
	os.Remove(f) // a vanished file keeps the last good value rather than opening the gate
	again()
	if got := h.MinVersion(); got != "0.0.13" {
		t.Errorf("file removed: %q", got)
	}
}

// Each fighter of a fight is its player's own partner (TFighter): the server puts the players' records into the
// creator's fight (the places stay the fight's), refuses a partner the package cannot show, and a player that sent
// none (an older game) keeps the one the fight names.
func TestFighters(t *testing.T) {
	var got []byte
	h := New(Config{
		CheckFighter: func(rec []byte) error {
			if rec[1] == 99 {
				return errors.New("species 99 cannot be an online partner")
			}
			return nil
		},
		NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
			got = append([]byte(nil), arena...)
			return match.Config{TicksPerSecond: 5}, &stubRef{endAt: 1000}, nil
		}})
	a, b := pair(h)
	rec := func(species, stat byte) []byte {
		r := make([]byte, proto.FighterLen)
		r[1], r[2], r[15], r[39] = species, 0x55, stat, 7
		return r
	}
	b.send(proto.TFighter, 5, &proto.Writer{B: rec(99, 1)})
	if b.last().Type != proto.TError || b.last().Body[0] != proto.ErrBadFighter {
		t.Fatal("a partner the package cannot show", b.last())
	}
	a.send(proto.TFighter, 6, &proto.Writer{B: rec(40, 200)})
	b.send(proto.TFighter, 7, &proto.Writer{B: rec(41, 210)})
	arena := make([]byte, proto.ArenaLen)
	arena[6+1], arena[6+40+1], arena[6+3], arena[6+40+3] = 3, 3, 0x11, 0x22
	a.send(proto.TStartMatch, 8, &proto.Writer{B: arena})
	b.wait(t, proto.TMatchStart)
	f0, f1 := got[6:46], got[46:86]
	if f0[1] != 40 || f0[15] != 200 || f0[39] != 0 || f1[1] != 41 || f1[15] != 210 || f1[39] != 1 {
		t.Fatalf("the players' partners are not the fight's: % x / % x", f0, f1)
	}
	if f0[2] != 0 || f0[3] != 0x11 || f1[3] != 0x22 {
		t.Fatal("a player's record moved the fight's places")
	}
	if arena[6+1] != 3 {
		t.Fatal("the creator's frame was written")
	}
}
