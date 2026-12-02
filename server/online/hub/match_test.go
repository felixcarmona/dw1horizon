package hub

import (
	"testing"
	"time"

	"dw1horizon/online/match"
	"dw1horizon/online/proto"
)

type stubRef struct{ n, endAt int }

func (r *stubRef) Step(p []uint32) (bool, error) { r.n++; return r.n >= r.endAt, nil }
func (r *stubRef) Hash() uint32                  { return uint32(r.n) }
func (r *stubRef) Winner() int                   { return 0 }

// manual clock: the test closes each tick itself
func manual() (func(int) (<-chan time.Time, func()), chan time.Time) {
	c := make(chan time.Time)
	return func(int) (<-chan time.Time, func()) { return c, func() {} }, c
}

func newMatchHub(end int) (*Hub, chan time.Time) {
	clk, c := manual()
	return New(Config{Clock: clk, NewMatch: func(n int, arena []byte) (match.Config, match.Referee, error) {
		return match.Config{TicksPerSecond: 20, DisconnectTicks: 2}, &stubRef{endAt: end}, nil
	}}), c
}

func pair(h *Hub) (*client, *client) {
	a, b := h.client(), h.client()
	hello(a, "1.0.0", 1)
	hello(b, "1.0.0", 2)
	a.send(proto.TCreateRoom, 1, &proto.Writer{})
	code := (&proto.Reader{B: a.got[len(a.got)-2].Body}).Str()
	b.send(proto.TJoinRoom, 2, (&proto.Writer{}).Str(code))
	return a, b
}

func (c *client) wait(t *testing.T, typ uint8) proto.Frame {
	for i := 0; i < 200; i++ {
		for _, f := range c.snapshot() {
			if f.Type == typ {
				return f
			}
		}
		time.Sleep(5 * time.Millisecond)
	}
	t.Fatalf("no frame of type %d", typ)
	return proto.Frame{}
}

func TestMatchRuns(t *testing.T) {
	h, clk := newMatchHub(3)
	a, b := pair(h)
	b.send(proto.TStartMatch, 3, &proto.Writer{})
	if b.last().Body[0] != proto.ErrNotOwner {
		t.Fatal("only the creator starts")
	}
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	a.wait(t, proto.TMatchStart)
	b.wait(t, proto.TMatchStart)
	a.send(proto.TOrder, 0, (&proto.Writer{}).U32(0x40))
	for i := 0; i < 3; i++ {
		clk <- time.Now()
	}
	f := b.wait(t, proto.TResult)
	if w := f.Body[0]; w != 0 {
		t.Fatal("winner", w)
	}
	r := &proto.Reader{B: a.wait(t, proto.TTick).Body}
	if r.U32() != 1 || r.U8() != 2 || r.U32() != 0x40 {
		t.Fatal("tick 1 carries a's order")
	}
	for i := 0; i < 100 && h.Rooms() > 0 && len(h.users) > 0; i++ {
		time.Sleep(5 * time.Millisecond)
	}
}

func TestDropAndComeBack(t *testing.T) {
	h, clk := newMatchHub(1000)
	a, b := pair(h)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	b.wait(t, proto.TMatchStart)
	clk <- time.Now()
	b.s.Leave() // the socket drops
	clk <- time.Now()
	// b comes back on a new connection with the same key before the grace (2 ticks) runs out
	b2 := h.client()
	hello(b2, "1.0.0", 2)
	b2.wait(t, proto.TMatchStart)
	clk <- time.Now()
	b2.wait(t, proto.TTick)
	// and drops again for good: a wins by disconnect
	b2.s.Leave()
	for i := 0; i < 5; i++ {
		select { // the match ends before the fifth: nobody reads after that
		case clk <- time.Now():
		case <-time.After(100 * time.Millisecond):
		}
	}
	f := a.wait(t, proto.TResult)
	if f.Body[0] != 0 || f.Body[1] != proto.ReasonDisconnect {
		t.Fatal(f.Body)
	}
}

func TestLeaveIsSurrender(t *testing.T) {
	h, clk := newMatchHub(1000)
	a, b := pair(h)
	a.send(proto.TStartMatch, 4, &proto.Writer{})
	b.wait(t, proto.TMatchStart)
	b.send(proto.TLeaveRoom, 9, &proto.Writer{})
	clk <- time.Now()
	f := a.wait(t, proto.TResult)
	if f.Body[0] != 0 || f.Body[1] != proto.ReasonSurrender {
		t.Fatal(f.Body)
	}
}
