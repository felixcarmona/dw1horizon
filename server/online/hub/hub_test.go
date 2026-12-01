package hub

import (
	"sync"
	"testing"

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
	if !hello(func() *client { c := New(Config{MinVersion: "1.0.0", AllowDev: true}).client(); return c }(), "dev", 1) {
		t.Error("staging must accept dev")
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
