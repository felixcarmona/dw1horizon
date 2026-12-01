// Package hub holds the rooms and identities of the online server. It knows
// nothing about the network: a connection is a Session whose frames go out
// through a Send function, so the logic is tested without sockets.
package hub

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"strconv"
	"strings"
	"sync"
	"time"

	"dw1horizon/online/match"
	"dw1horizon/online/proto"
)

type Config struct {
	MinVersion string // "major.minor.patch"; empty accepts every version
	AllowDev   bool   // accept the version "dev" (a staging instance)
	RoomSize   int    // 0 means 2
	// NewMatch makes the rules and the referee of a fight for n fighters. Nil: matches cannot start.
	NewMatch func(n int) (match.Config, match.Referee, error)
	// Clock returns the channel that closes ticks for a rate in ticks per second (nil: a real ticker).
	Clock func(tps int) (<-chan time.Time, func())
}

type Hub struct {
	cfg   Config
	mu    sync.Mutex
	rooms map[string]*room
	users map[string]*Session // by id, for the reconnect of a fighter in a running match
}

type room struct {
	code    string
	members []*Session
	m       *match.Match // set while a match runs
	slots   []string     // user id of each fighter of the running match
}

func New(cfg Config) *Hub {
	if cfg.RoomSize == 0 {
		cfg.RoomSize = 2
	}
	return &Hub{cfg: cfg, rooms: map[string]*room{}, users: map[string]*Session{}}
}

// Session is one connection. Send must not block for long; the network layer
// gives it a queue.
type Session struct {
	h    *Hub
	Send func([]byte)
	id   string
	room *room
	idx  int // fighter index in the room's running match
	// dropped: the connection is gone but the fighter may come back; left: it left on purpose
	dropped, left bool
}

func (h *Hub) NewSession(send func([]byte)) *Session { return &Session{h: h, Send: send} }

func (s *Session) ID() string { return s.id }

func (s *Session) reply(t uint8, req uint16, w *proto.Writer) {
	s.Send(proto.Frame{Type: t, Req: req, Body: w.B}.Encode())
}

func (s *Session) fail(req uint16, code uint8, text string) {
	s.reply(proto.TError, req, (&proto.Writer{}).U8(code).Str(text))
}

// Handle processes one frame from the client. It returns false when the
// connection must be closed.
func (s *Session) Handle(raw []byte) bool {
	f, err := proto.Decode(raw)
	if err != nil {
		return false
	}
	r := &proto.Reader{B: f.Body}
	if f.Type == proto.THello {
		return s.hello(f.Req, r)
	}
	if s.id == "" {
		s.fail(f.Req, proto.ErrNoHello, "hello first")
		return false
	}
	switch f.Type {
	case proto.TCreateRoom:
		s.create(f.Req)
	case proto.TJoinRoom:
		code := strings.ToUpper(r.Str())
		if r.Err != nil {
			s.fail(f.Req, proto.ErrBadFrame, "bad frame")
			return false
		}
		s.join(f.Req, code)
	case proto.TStartMatch:
		s.startMatch(f.Req)
	case proto.TOrder:
		pad := r.U32()
		if m, i := s.live(); m != nil && r.Err == nil {
			m.Order(i, pad)
		}
	case proto.THash:
		tick, hh := r.U32(), r.U32()
		if m, i := s.live(); m != nil && r.Err == nil {
			m.Hash(i, int(tick), hh)
		}
	case proto.TSurrender:
		if m, i := s.live(); m != nil {
			m.Surrender(i)
		}
	case proto.TLeaveRoom:
		if m, i := s.live(); m != nil {
			m.Surrender(i)
		}
		s.left = true
		s.Leave()
		s.reply(proto.TLeftRoom, f.Req, &proto.Writer{})
	default:
		s.fail(f.Req, proto.ErrBadFrame, "unknown type")
		return false
	}
	return true
}

func (s *Session) hello(req uint16, r *proto.Reader) bool {
	ver, key := r.Str(), r.Bytes()
	if r.Err != nil || len(key) != 16 || s.id != "" {
		return false
	}
	if !s.h.versionOK(ver) {
		s.reply(proto.TReject, req, (&proto.Writer{}).U8(proto.RejectVersion).Str(s.h.cfg.MinVersion))
		return false
	}
	sum := sha256.Sum256(key) // the id is public, the key is not
	s.id = hex.EncodeToString(sum[:6])
	s.reply(proto.TWelcome, req, (&proto.Writer{}).Str(s.id))
	s.h.reattach(s)
	return true
}

func (h *Hub) versionOK(v string) bool {
	if h.cfg.MinVersion == "" {
		return true
	}
	if v == "dev" {
		return h.cfg.AllowDev
	}
	a, b := parseVer(v), parseVer(h.cfg.MinVersion)
	if a == nil {
		return false
	}
	for i := range b {
		if a[i] != b[i] {
			return a[i] > b[i]
		}
	}
	return true
}

func parseVer(v string) []int {
	p := strings.Split(strings.TrimPrefix(v, "v"), ".")
	if len(p) != 3 {
		return nil
	}
	out := make([]int, 3)
	for i, x := range p {
		n, err := strconv.Atoi(x)
		if err != nil || n < 0 {
			return nil
		}
		out[i] = n
	}
	return out
}

const codeAlphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789" // no 0 O 1 I L

func (h *Hub) newCode() string {
	for {
		b := make([]byte, 5)
		rand.Read(b)
		for i := range b {
			b[i] = codeAlphabet[int(b[i])%len(codeAlphabet)]
		}
		if _, used := h.rooms[string(b)]; !used {
			return string(b)
		}
	}
}

func (s *Session) create(req uint16) {
	h := s.h
	h.mu.Lock()
	if s.room != nil {
		h.mu.Unlock()
		s.fail(req, proto.ErrInRoom, "already in a room")
		return
	}
	rm := &room{code: h.newCode(), members: []*Session{s}}
	h.rooms[rm.code] = rm
	s.room = rm
	h.mu.Unlock()
	s.reply(proto.TRoomCreated, req, (&proto.Writer{}).Str(rm.code))
	s.h.announce(rm, req, s)
}

func (s *Session) join(req uint16, code string) {
	h := s.h
	h.mu.Lock()
	rm := h.rooms[code]
	switch {
	case s.room != nil:
		h.mu.Unlock()
		s.fail(req, proto.ErrInRoom, "already in a room")
		return
	case rm == nil:
		h.mu.Unlock()
		s.fail(req, proto.ErrNoRoom, "no such room")
		return
	case len(rm.members) >= h.cfg.RoomSize:
		h.mu.Unlock()
		s.fail(req, proto.ErrRoomFull, "room full")
		return
	}
	rm.members = append(rm.members, s)
	s.room = rm
	h.mu.Unlock()
	h.announce(rm, req, s)
}

// announce sends the room state to every member: the reply (with the request
// id) to replyTo, an event (request id 0) to the others.
func (h *Hub) announce(rm *room, req uint16, replyTo *Session) {
	h.mu.Lock()
	ms := append([]*Session(nil), rm.members...)
	h.mu.Unlock()
	w := (&proto.Writer{}).Str(rm.code).U8(uint8(len(ms)))
	for _, m := range ms {
		w.Str(m.id)
	}
	for _, m := range ms {
		r := uint16(0)
		if m == replyTo {
			r = req
		}
		m.reply(proto.TRoomState, r, w)
	}
}

// Leave takes the session out of its room (also on disconnect).
func (s *Session) Leave() {
	h := s.h
	h.mu.Lock()
	rm := s.room
	if rm == nil {
		h.mu.Unlock()
		return
	}
	if rm.m != nil && !s.left {
		// the connection dropped in a running match: the fighter has a grace period to come back
		s.dropped = true
		h.mu.Unlock()
		rm.m.Disconnected(s.idx)
		return
	}
	s.room = nil
	for i, m := range rm.members {
		if m == s {
			rm.members = append(rm.members[:i], rm.members[i+1:]...)
			break
		}
	}
	empty := len(rm.members) == 0
	if empty {
		delete(h.rooms, rm.code)
	}
	h.mu.Unlock()
	if !empty {
		h.announce(rm, 0, nil)
	}
}

func (h *Hub) Rooms() int { h.mu.Lock(); defer h.mu.Unlock(); return len(h.rooms) }

// live returns the running match of the session's room and its fighter index.
func (s *Session) live() (*match.Match, int) {
	s.h.mu.Lock()
	defer s.h.mu.Unlock()
	if s.room == nil || s.room.m == nil {
		return nil, 0
	}
	return s.room.m, s.idx
}

func (s *Session) startMatch(req uint16) {
	h := s.h
	h.mu.Lock()
	rm := s.room
	switch {
	case rm == nil:
		h.mu.Unlock()
		s.fail(req, proto.ErrNotInRoom, "not in a room")
		return
	case rm.members[0] != s:
		h.mu.Unlock()
		s.fail(req, proto.ErrNotOwner, "only the room's creator starts")
		return
	case len(rm.members) < h.cfg.RoomSize:
		h.mu.Unlock()
		s.fail(req, proto.ErrNotFull, "room not full")
		return
	case rm.m != nil:
		h.mu.Unlock()
		s.fail(req, proto.ErrInMatch, "already started")
		return
	case h.cfg.NewMatch == nil:
		h.mu.Unlock()
		s.fail(req, proto.ErrNoMatch, "matches are off")
		return
	}
	cfg, ref, err := h.cfg.NewMatch(len(rm.members))
	if err != nil {
		h.mu.Unlock()
		s.fail(req, proto.ErrNoMatch, err.Error())
		return
	}
	sends := make([]func([]byte), len(rm.members))
	rm.slots = nil
	for i, m := range rm.members {
		m.idx = i
		sends[i] = m.Send
		rm.slots = append(rm.slots, m.id)
		h.users[m.id] = m
	}
	m := match.New(cfg, ref, sends)
	rm.m = m
	h.mu.Unlock()
	m.Start()
	go h.run(rm, m, cfg.TicksPerSecond)
}

// run closes the match's ticks on the clock until it is over, then frees the room's fighters.
func (h *Hub) run(rm *room, m *match.Match, tps int) {
	if tps == 0 {
		tps = 20
	}
	var c <-chan time.Time
	var stop func()
	if h.cfg.Clock != nil {
		c, stop = h.cfg.Clock(tps)
	} else {
		t := time.NewTicker(time.Second / time.Duration(tps))
		c, stop = t.C, t.Stop
	}
	defer stop()
	for range c {
		if m.Tick() {
			break
		}
	}
	h.mu.Lock()
	rm.m = nil
	for _, id := range rm.slots {
		delete(h.users, id)
	}
	rm.slots = nil
	// fighters whose connection never came back leave the room now
	kept := rm.members[:0]
	for _, m := range rm.members {
		if m.dropped {
			m.room = nil
		} else {
			kept = append(kept, m)
		}
	}
	rm.members = kept
	if len(kept) == 0 {
		delete(h.rooms, rm.code)
	}
	h.mu.Unlock()
}

// reattach gives a fighter whose connection dropped in a running match its new connection.
func (h *Hub) reattach(s *Session) {
	h.mu.Lock()
	old := h.users[s.id]
	if old == nil || old == s || old.room == nil || old.room.m == nil {
		h.mu.Unlock()
		return
	}
	rm, idx := old.room, old.idx
	if old.room != nil && old.Send != nil && !old.dropped {
		h.mu.Unlock()
		return // the old connection is still there: no takeover
	}
	s.room, s.idx = rm, idx
	rm.members[idx] = s
	h.users[s.id] = s
	m := rm.m
	h.mu.Unlock()
	m.Reconnected(idx, s.Send)
}
