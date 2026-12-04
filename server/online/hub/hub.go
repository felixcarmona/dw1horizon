// Package hub holds the rooms and identities of the online server. It knows
// nothing about the network: a connection is a Session whose frames go out
// through a Send function, so the logic is tested without sockets.
package hub

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"os"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"dw1horizon/online/match"
	"dw1horizon/online/proto"
)

type Config struct {
	MinVersion string // "major.minor.patch"; empty accepts every version
	// MinVersionFile: a file holding a "major.minor.patch" that is read again (at most every 2 s) so the minimum can
	// be raised without a restart (a release step writes it). The effective minimum is the higher of this and
	// MinVersion; a missing or unparsable file counts as none, so the file can never lower the flag.
	MinVersionFile string
	AllowDev       bool // accept development builds (a staging instance); see isDev
	RoomSize       int  // 0 means 2
	MaxRooms       int  // 0: no limit; past it TCreateRoom fails with ErrTooMany
	// RoomTTL: a room with no running match is closed this long after its last change (create, join, leave, match
	// end); its members get TLeftRoom (request 0) and its code is free again. 0 means 15 minutes.
	RoomTTL time.Duration
	// TimeLimit: the time limit of a match whose NewMatch config has none (converted to ticks at its rate). 0: none.
	TimeLimit time.Duration
	// Closed reports the kill switch (maintenance, shutting down): no new rooms or matches; running matches finish.
	Closed func() bool
	// Now is the clock of room expiry (nil: time.Now).
	Now func() time.Time
	// NewMatch makes the rules and the referee of a fight for n fighters; arena is the fight the room's creator sent
	// in TStartMatch (proto.ArenaLen bytes) or nil. Nil: matches cannot start.
	NewMatch func(n int, arena []byte) (match.Config, match.Referee, error)
	// CheckFighter says why a player's partner (TFighter) cannot fight, or nil (the referee package's partners). Nil:
	// any record.
	CheckFighter func(rec []byte) error
	// HasMap says whether a room may be made on this map (a screen): the referee package holds a kit for it. Nil: any.
	HasMap func(screen int) bool
	// Logf: where a line on each match's end goes (nil: none).
	Logf func(format string, args ...any)
	// Clock returns the channel that closes ticks for a rate in ticks per second (nil: a real ticker).
	Clock func(tps int) (<-chan time.Time, func())
}

type Hub struct {
	cfg   Config
	mu    sync.Mutex
	rooms map[string]*room
	users map[string]*Session // by id, for the reconnect of a fighter in a running match
	// counters for /metrics
	matches                      atomic.Int64 // running
	matchesTotal, ticks, expired atomic.Int64
	roomsTotal, rejected         atomic.Int64
	minMu                        sync.Mutex
	minRead                      time.Time
	minFile                      string // last valid content of MinVersionFile
}

type room struct {
	code    string
	screen  int // the room's map (TCreateRoom), -1 none: then any fight may start
	members []*Session
	m       *match.Match // set while a match runs
	// ended: the match that ended last, which still takes its clients' late THash and TEnd until endedUntil (the
	// server can close the last tick before the games have run it)
	ended      *match.Match
	endedUntil time.Time
	slots      []string  // user id of each fighter of the running match
	touched    time.Time // last change, for the expiry
}

func New(cfg Config) *Hub {
	if cfg.RoomSize == 0 {
		cfg.RoomSize = 2
	}
	if cfg.RoomTTL == 0 {
		cfg.RoomTTL = 15 * time.Minute
	}
	if cfg.Now == nil {
		cfg.Now = time.Now
	}
	return &Hub{cfg: cfg, rooms: map[string]*room{}, users: map[string]*Session{}}
}

func (h *Hub) closed() bool { return h.cfg.Closed != nil && h.cfg.Closed() }

// Stats are the hub's counters (the server's /metrics).
type Stats struct {
	Rooms, Matches                                     int
	RoomsTotal, MatchesTotal, Ticks, Expired, Rejected int64
}

func (h *Hub) Stats() Stats {
	h.mu.Lock()
	n := len(h.rooms)
	h.mu.Unlock()
	return Stats{Rooms: n, Matches: int(h.matches.Load()), RoomsTotal: h.roomsTotal.Load(),
		MatchesTotal: h.matchesTotal.Load(), Ticks: h.ticks.Load(), Expired: h.expired.Load(), Rejected: h.rejected.Load()}
}

// Matches is the number of matches running (a shutdown waits for it to reach 0).
func (h *Hub) Matches() int { return int(h.matches.Load()) }

// Expire closes the rooms with no running match whose last change is older than RoomTTL. The server calls it
// now and then; it returns how many it closed.
func (h *Hub) Expire() int {
	now := h.cfg.Now()
	var gone []*room
	h.mu.Lock()
	for code, rm := range h.rooms {
		if rm.m == nil && now.Sub(rm.touched) >= h.cfg.RoomTTL {
			delete(h.rooms, code)
			gone = append(gone, rm)
			for _, s := range rm.members {
				s.room = nil
			}
		}
	}
	h.mu.Unlock()
	for _, rm := range gone {
		for _, s := range rm.members {
			s.reply(proto.TLeftRoom, 0, &proto.Writer{})
		}
	}
	h.expired.Add(int64(len(gone)))
	return len(gone)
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
	fighter       []byte // the player's partner (TFighter), nil none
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
		screen := -1
		if len(r.B) > 0 {
			screen = int(r.U16())
			if r.Err != nil {
				s.fail(f.Req, proto.ErrBadFrame, "bad frame")
				return false
			}
		}
		s.create(f.Req, screen)
	case proto.TJoinRoom:
		code := strings.ToUpper(r.Str())
		if r.Err != nil {
			s.fail(f.Req, proto.ErrBadFrame, "bad frame")
			return false
		}
		s.join(f.Req, code)
	case proto.TFighter:
		if len(r.B) != proto.FighterLen {
			s.fail(f.Req, proto.ErrBadFrame, "bad fighter")
			return true
		}
		if c := s.h.cfg.CheckFighter; c != nil {
			if err := c(r.B); err != nil {
				s.h.mu.Lock()
				s.fighter = nil
				s.h.mu.Unlock()
				s.fail(f.Req, proto.ErrBadFighter, err.Error())
				return true
			}
		}
		s.h.mu.Lock()
		s.fighter = append([]byte(nil), r.B...)
		s.h.mu.Unlock()
	case proto.TStartMatch:
		if len(r.B) != 0 && len(r.B) != proto.ArenaLen {
			s.fail(f.Req, proto.ErrBadFrame, "bad fight")
			return true
		}
		s.startMatch(f.Req, append([]byte(nil), r.B...))
	case proto.TReady:
		stamp := r.U32()
		if m, i := s.live(); m != nil {
			m.Ready(i, stamp, r.Err == nil)
		}
	case proto.TEnd:
		tick, win, why := r.U32(), r.U8(), r.U8()
		if m, i := s.recent(); m != nil && r.Err == nil {
			m.End(i, int(tick), int(win), int(why))
		}
	case proto.TOrder:
		pad := r.U32()
		if m, i := s.live(); m != nil && r.Err == nil {
			m.Order(i, pad)
		}
	case proto.THash:
		tick, hh := r.U32(), r.U32()
		if m, i := s.recent(); m != nil && r.Err == nil {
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
		s.h.rejected.Add(1)
		s.reply(proto.TReject, req, (&proto.Writer{}).U8(proto.RejectVersion).Str(s.h.MinVersion()))
		return false
	}
	sum := sha256.Sum256(key) // the id is public, the key is not
	s.id = hex.EncodeToString(sum[:6])
	s.reply(proto.TWelcome, req, (&proto.Writer{}).Str(s.id))
	s.h.reattach(s)
	return true
}

// isDev: a development build. Horizon Play's version is "DEV" when built without one, and test builds carry "-dev"
// (0.0.12-dev.3); "dev" alone is the emulator host's. One rule for both sides: any of these is a dev build.
func isDev(v string) bool {
	l := strings.ToLower(v)
	return l == "dev" || strings.Contains(l, "-dev")
}

// MinVersion: the oldest version that may play now (the flag, or the higher one in MinVersionFile); "" accepts all.
func (h *Hub) MinVersion() string {
	min := h.cfg.MinVersion
	if h.cfg.MinVersionFile == "" {
		return min
	}
	h.minMu.Lock()
	defer h.minMu.Unlock()
	if time.Since(h.minRead) > 2*time.Second {
		h.minRead = time.Now()
		if b, err := os.ReadFile(h.cfg.MinVersionFile); err == nil {
			if f := strings.TrimPrefix(strings.TrimSpace(string(b)), "v"); parseVer(f) != nil && !isDev(f) {
				if f != h.minFile && h.cfg.Logf != nil {
					h.cfg.Logf("minimum version from %s: %s", h.cfg.MinVersionFile, f)
				}
				h.minFile = f
			}
		}
	}
	if h.minFile != "" && (min == "" || verLess(parseVer(min), parseVer(h.minFile))) {
		return h.minFile
	}
	return min
}

func verLess(a, b []int) bool {
	if a == nil || b == nil {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return a[i] < b[i]
		}
	}
	return false
}

func (h *Hub) versionOK(v string) bool {
	min := h.MinVersion()
	if isDev(v) {
		return h.cfg.AllowDev || min == ""
	}
	if min == "" {
		return true
	}
	a, b := parseVer(v), parseVer(min)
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

// LateFrames: how long after a match ends its clients' THash and TEnd are still compared.
const LateFrames = 10 * time.Second

// GameTPS: the game's logic rate (a tick every 3 frames at 60 Hz). A match with a fight from the game (an arena in
// TStartMatch) runs at most this fast: the game takes a tick when its TTick is in, so a slower clock is followed.
const GameTPS = 20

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

func (s *Session) create(req uint16, screen int) {
	h := s.h
	if h.closed() {
		s.fail(req, proto.ErrClosed, "closed for maintenance")
		return
	}
	if screen >= 0 && h.cfg.HasMap != nil && !h.cfg.HasMap(screen) {
		s.fail(req, proto.ErrNoMap, "no such map")
		return
	}
	h.mu.Lock()
	if s.room != nil {
		h.mu.Unlock()
		s.fail(req, proto.ErrInRoom, "already in a room")
		return
	}
	if h.cfg.MaxRooms > 0 && len(h.rooms) >= h.cfg.MaxRooms {
		h.mu.Unlock()
		s.fail(req, proto.ErrTooMany, "too many rooms")
		return
	}
	rm := &room{code: h.newCode(), screen: screen, members: []*Session{s}, touched: h.cfg.Now()}
	h.rooms[rm.code] = rm
	h.roomsTotal.Add(1)
	s.room = rm
	h.mu.Unlock()
	w := (&proto.Writer{}).Str(rm.code)
	if screen >= 0 {
		w.U16(uint16(screen))
	}
	s.reply(proto.TRoomCreated, req, w)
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
	rm.touched = h.cfg.Now()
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
	if rm.screen >= 0 {
		w.U16(uint16(rm.screen))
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
	rm.touched = h.cfg.Now()
	for i, m := range rm.members {
		if m == s {
			rm.members = append(rm.members[:i], rm.members[i+1:]...)
			break
		}
	}
	empty := len(rm.members) == 0
	if empty && h.rooms[rm.code] == rm {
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

// recent is live, or the room's match that has just ended (its clients' last hashes and TEnd still count).
func (s *Session) recent() (*match.Match, int) {
	s.h.mu.Lock()
	defer s.h.mu.Unlock()
	switch {
	case s.room == nil:
		return nil, 0
	case s.room.m != nil:
		return s.room.m, s.idx
	case s.room.ended != nil && s.h.cfg.Now().Before(s.room.endedUntil):
		return s.room.ended, s.idx
	}
	return nil, 0
}

func (s *Session) startMatch(req uint16, arena []byte) {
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
	case h.closed():
		h.mu.Unlock()
		s.fail(req, proto.ErrClosed, "closed for maintenance")
		return
	}
	if len(arena) == 0 {
		arena = nil
	}
	if arena != nil && rm.screen >= 0 && int(binary.BigEndian.Uint16(arena)) != rm.screen {
		h.mu.Unlock()
		s.fail(req, proto.ErrNoMap, "the fight is not on the room's map")
		return
	}
	if arena != nil { // each fighter is its player's partner (TFighter); the creator's fight gives the screen and places
		arena = append([]byte(nil), arena...)
		for i, m := range rm.members {
			if i >= 2 {
				break
			}
			rec := arena[6+proto.FighterLen*i : 6+proto.FighterLen*(i+1)]
			if m.fighter != nil {
				composeFighter(rec, m.fighter, i)
				continue
			}
			// a player that sent no partner (an older game) fights with the one the creator's fight names
			if c := h.cfg.CheckFighter; c != nil {
				if err := c(rec); err != nil {
					h.mu.Unlock()
					s.fail(req, proto.ErrBadFighter, err.Error())
					return
				}
			}
		}
	}
	cfg, ref, err := h.cfg.NewMatch(len(rm.members), arena)
	if err != nil {
		h.mu.Unlock()
		s.fail(req, proto.ErrNoMatch, err.Error())
		return
	}
	if cfg.Seed == 0 { // every match its own seed: the game drops a TMatchStart that repeats its last fight's
		var b [4]byte
		rand.Read(b[:])
		cfg.Seed = binary.BigEndian.Uint32(b[:]) | 1
	}
	if arena != nil && (cfg.TicksPerSecond <= 0 || cfg.TicksPerSecond > GameTPS) {
		cfg.TicksPerSecond = GameTPS // the game runs at most this many ticks a second (lockstep: slower is fine)
	}
	if cfg.TimeLimitTicks == 0 && h.cfg.TimeLimit > 0 {
		tps := cfg.TicksPerSecond
		if tps <= 0 {
			tps = 20
		}
		cfg.TimeLimitTicks = int(h.cfg.TimeLimit * time.Duration(tps) / time.Second)
	}
	sends := make([]func([]byte), len(rm.members))
	rm.slots = nil
	for i, m := range rm.members {
		m.idx = i
		sends[i] = m.Send
		rm.slots = append(rm.slots, m.id)
		h.users[m.id] = m
	}
	if cfg.Arena == nil {
		cfg.Arena = arena
	}
	m := match.New(cfg, ref, sends)
	rm.m = m
	h.matches.Add(1)
	h.matchesTotal.Add(1)
	h.mu.Unlock()
	m.Start()
	go h.run(rm, m)
}

// composeFighter puts a player's partner (rec, its TFighter) into fighter i of a fight (dst): species, stats,
// techniques, priorities and discipline are the player's; the place (bytes 2-13) stays the fight's, the team is i.
func composeFighter(dst, rec []byte, i int) {
	copy(dst[0:2], rec[0:2])
	copy(dst[14:39], rec[14:39])
	dst[39] = byte(i)
}

// run closes the match's ticks on a clock at the match's own rate until it is over, then frees the room's fighters.
func (h *Hub) run(rm *room, m *match.Match) {
	defer h.matches.Add(-1)
	tps := m.Config().TicksPerSecond // the match's rate, defaults filled in: the same number its TMatchStart carried
	var c <-chan time.Time
	var stop func()
	if h.cfg.Logf != nil {
		defer time.AfterFunc(LateFrames, func() {
			st := m.Stats()
			h.cfg.Logf("match %s: %d ticks, winner %d reason %d, desyncs %d (first: tick, fighter, server, client %x), client ends disagreeing %d, client ends %v",
				rm.code, st.Ticks, st.Win, st.Why, st.Desyncs, st.FirstDesync, st.EndMismatch, st.Ends)
		})
	}
	if h.cfg.Clock != nil {
		c, stop = h.cfg.Clock(tps)
	} else {
		t := time.NewTicker(time.Second / time.Duration(tps))
		c, stop = t.C, t.Stop
	}
	defer stop()
	for range c {
		h.ticks.Add(1)
		if m.Tick() {
			break
		}
	}
	if c, ok := m.Referee().(interface{ Close() }); ok {
		c.Close()
	}
	h.mu.Lock()
	rm.m = nil
	rm.touched = h.cfg.Now()
	rm.ended, rm.endedUntil = m, rm.touched.Add(LateFrames)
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
	if len(kept) == 0 && h.rooms[rm.code] == rm {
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
