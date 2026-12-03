// Package match runs one fight on the server: it closes ticks on the server's
// clock, applies each fighter's latest pad word, steps the referee and tells
// every client what the tick was. Clients never wait for each other: a pad
// that arrives late is simply used from the next tick.
package match

import (
	"sync"

	"dw1horizon/online/proto"
)

// Referee is the combat module (or a stand-in in tests).
type Referee interface {
	// Step runs one tick with each fighter's pad word. It returns true when the fight is over.
	Step(pads []uint32) (done bool, err error)
	// Hash is the hash of the combat state after the last Step; clients hash the same state.
	Hash() uint32
	// Winner is the fighter that won, or -1 for a draw; valid when Step said done, and
	// at the time limit it says who is ahead.
	Winner() int
}

type Config struct {
	TicksPerSecond  int    // sent to the clients; the hub's clock runs at this rate (0 means 20, at most 255)
	TimeLimitTicks  int    // 0: none; sent to the clients at the end of TMatchStart
	DisconnectTicks int    // a fighter gone for longer than this forfeits; 0 means 10 seconds' worth
	HistoryTicks    int    // how many past hashes are kept for comparison; 0 means 256
	Seed            uint32 // the fight's random seed, sent to every client in TMatchStart (the game seeds rand with it)
	// Arena: the fight (proto.ArenaLen bytes, from TStartMatch), appended to TMatchStart so the game can set the
	// fight up. With it the match waits for every fighter's TReady before it closes tick 1.
	Arena []byte
	// ReadyTicks: with an arena, how long (in ticks of the clock) the match waits for TReady; a fighter not ready by
	// then loses (ReasonDisconnect; nobody ready: a draw). 0 means 60 seconds' worth.
	ReadyTicks int
	// Stamp: the referee's battle stamp (its build's hash of the combat code); 0: not checked. A fighter whose TReady
	// carries another stamp, or none, ends the match with ReasonVersion and no winner.
	Stamp uint32
}

// Starter is a referee that takes the match's seed and tick limit (the ones TMatchStart carries) before tick 1.
type Starter interface {
	Start(seed uint32, limitTicks int)
}

// StartHasher is a referee that knows the hash of the start state (the game's tick 0).
type StartHasher interface {
	StartHash() uint32
}

// Ender is a referee that decides the fight itself (the combat module's TEnd): Winner and Reason are its decision
// once Step said done. A referee without it ends every fight as a KO.
type Ender interface {
	Reason() int
}

type fighter struct {
	send        func([]byte)
	pad         uint32
	gone        bool
	goneSince   int
	surrendered bool
	ready       bool
	end         []int // the client's TEnd: tick, winner, reason (nil until it sends one)
	endChecked  bool
}

type Match struct {
	cfg  Config
	ref  Referee
	mu   sync.Mutex
	f    []*fighter
	tick int
	hist map[int]uint32
	tf   map[int][]byte // the TTick frames of the last HistoryTicks ticks, replayed to a fighter that comes back
	done bool
	wait int // clock ticks spent waiting for TReady
	// the result sent in TResult, and how many clients' TEnd disagreed with it (or with each other)
	Win, Why    int
	EndMismatch int
	desyncs     int
	firstDesync []uint32 // the first: tick, fighter, the server's hash, the client's
}

// Stats is a match's outcome as the server saw it.
type Stats struct {
	Ticks, Win, Why, Desyncs, EndMismatch int
	Ends                                  [][]int  // each client's TEnd (tick, winner, reason), nil if none came
	FirstDesync                           []uint32 // tick, fighter, the server's hash, the client's (nil: none)
}

func (m *Match) Stats() Stats {
	m.mu.Lock()
	defer m.mu.Unlock()
	st := Stats{Ticks: m.tick, Win: m.Win, Why: m.Why, Desyncs: m.desyncs, EndMismatch: m.EndMismatch, FirstDesync: m.firstDesync}
	for _, f := range m.f {
		st.Ends = append(st.Ends, f.end)
	}
	return st
}

// New makes a match; sends[i] delivers frames to fighter i.
func New(cfg Config, ref Referee, sends []func([]byte)) *Match {
	if cfg.TicksPerSecond <= 0 {
		cfg.TicksPerSecond = 20
	}
	if cfg.TicksPerSecond > 255 {
		cfg.TicksPerSecond = 255
	}
	if cfg.DisconnectTicks == 0 {
		cfg.DisconnectTicks = 10 * cfg.TicksPerSecond
	}
	if cfg.HistoryTicks == 0 {
		cfg.HistoryTicks = 256
	}
	if cfg.ReadyTicks == 0 {
		cfg.ReadyTicks = 60 * cfg.TicksPerSecond
	}
	m := &Match{cfg: cfg, ref: ref, hist: map[int]uint32{}, tf: map[int][]byte{}, Win: -1, Why: -1}
	if s, ok := ref.(Starter); ok {
		s.Start(cfg.Seed, cfg.TimeLimitTicks)
	}
	if sh, ok := ref.(StartHasher); ok {
		m.hist[0] = sh.StartHash() // the start state: the game hashes it as tick 0
	}
	for _, s := range sends {
		m.f = append(m.f, &fighter{send: s, ready: len(cfg.Arena) == 0})
	}
	return m
}

func (m *Match) frame(t uint8, w *proto.Writer) []byte {
	return proto.Frame{Type: t, Body: w.B}.Encode()
}

func (m *Match) startBody(i int) *proto.Writer {
	w := (&proto.Writer{}).U8(uint8(i)).U8(uint8(len(m.f))).U8(uint8(m.cfg.TicksPerSecond)).U32(m.cfg.Seed).
		U32(uint32(m.cfg.TimeLimitTicks))
	w.B = append(w.B, m.cfg.Arena...)
	return w
}

// Referee is the match's referee (the hub closes it when the match ends, if it has a Close method).
func (m *Match) Referee() Referee { return m.ref }

// Config is the match's configuration with the defaults filled in.
func (m *Match) Config() Config { return m.cfg }

// Start tells every client the fight begins.
func (m *Match) Start() {
	m.mu.Lock()
	defer m.mu.Unlock()
	for i, f := range m.f {
		f.send(m.frame(proto.TMatchStart, m.startBody(i)))
	}
}

// Order records fighter i's pad word.
func (m *Match) Order(i int, pad uint32) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i >= 0 && i < len(m.f) && !m.f[i].gone {
		m.f[i].pad = pad & proto.PadMask
	}
}

// Ready marks fighter i's game as set up (TReady): with an arena, tick 1 closes once every fighter is. stamp is the
// game's battle stamp (has: the frame carried one); with Config.Stamp set, another stamp ends the match (ReasonVersion).
func (m *Match) Ready(i int, stamp uint32, has bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i < 0 || i >= len(m.f) || m.done {
		return
	}
	if m.cfg.Stamp != 0 && (!has || stamp != m.cfg.Stamp) {
		m.finish(255, proto.ReasonVersion)
		return
	}
	m.f[i].ready = true
}

// End records fighter i's TEnd and checks it against the match's result (and the other clients' ends).
func (m *Match) End(i, tick, win, why int) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i < 0 || i >= len(m.f) || m.f[i].end != nil {
		return
	}
	m.f[i].end = []int{tick, win, why}
	m.checkEnds()
}

// checkEnds counts a client TEnd that differs from another client's, or from the server's result once the match is
// over (a surrender or a disconnect is the server's to decide: the game only sees it as the TResult). Each TEnd is
// counted once.
func (m *Match) checkEnds() {
	var first []int
	for _, f := range m.f {
		if f.end == nil {
			continue
		}
		if first == nil {
			first = f.end
		}
		if f.endChecked {
			continue
		}
		bad := f.end[1] != first[1] || f.end[2] != first[2]
		if m.done && m.Why != proto.ReasonSurrender && m.Why != proto.ReasonDisconnect {
			bad = bad || f.end[1] != m.Win || f.end[2] != m.Why
		} else if !bad && !m.done {
			continue // checked again when the match is over
		}
		f.endChecked = true
		if bad {
			m.EndMismatch++
		}
	}
}

// Disconnected marks fighter i as gone (its pad reads 0 until it is back or the grace runs out).
func (m *Match) Disconnected(i int) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i >= 0 && i < len(m.f) && !m.f[i].gone {
		m.f[i].gone, m.f[i].goneSince, m.f[i].pad = true, m.tick, 0
	}
}

// Reconnected puts fighter i back with a new way to send frames.
func (m *Match) Reconnected(i int, send func([]byte)) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i >= 0 && i < len(m.f) && m.f[i].gone && !m.done {
		m.f[i].gone, m.f[i].send = false, send
		m.f[i].send(m.frame(proto.TMatchStart, m.startBody(i)))
		// the ticks it missed, oldest first, as far back as they are kept (the game skips the ones it already ran)
		for t := m.tick - m.cfg.HistoryTicks + 1; t <= m.tick; t++ {
			if fr, ok := m.tf[t]; ok {
				send(fr)
			}
		}
	}
}

func (m *Match) Surrender(i int) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i >= 0 && i < len(m.f) {
		m.f[i].surrendered = true
	}
}

// Hash compares a client's hash for a tick with the server's.
func (m *Match) Hash(i int, tick int, h uint32) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if i < 0 || i >= len(m.f) {
		return
	}
	if sh, ok := m.hist[tick]; ok && sh != h {
		if m.desyncs++; m.firstDesync == nil {
			m.firstDesync = []uint32{uint32(tick), uint32(i), sh, h}
		}
		m.f[i].send(m.frame(proto.TDesync, (&proto.Writer{}).U32(uint32(tick)).U32(sh)))
	}
}

// Tick closes one tick. It returns true when the match is over.
func (m *Match) Tick() bool {
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.done {
		return true
	}
	// who ends it before the tick runs
	for i, f := range m.f {
		switch {
		case f.surrendered:
			return m.finish(otherOf(i, len(m.f)), proto.ReasonSurrender)
		case f.gone && m.tick-f.goneSince > m.cfg.DisconnectTicks:
			return m.finish(otherOf(i, len(m.f)), proto.ReasonDisconnect)
		}
	}
	if !m.readyAll() {
		return m.done
	}
	pads := make([]uint32, len(m.f))
	for i, f := range m.f {
		pads[i] = f.pad
	}
	done, err := m.ref.Step(pads)
	if err != nil {
		return m.finish(255, proto.ReasonKO)
	}
	m.tick++
	m.hist[m.tick] = m.ref.Hash()
	delete(m.hist, m.tick-m.cfg.HistoryTicks)
	w := (&proto.Writer{}).U32(uint32(m.tick)).U8(uint8(len(pads)))
	for _, p := range pads {
		w.U32(p)
	}
	fr := m.frame(proto.TTick, w)
	m.tf[m.tick] = fr
	delete(m.tf, m.tick-m.cfg.HistoryTicks)
	for _, f := range m.f {
		if !f.gone {
			f.send(fr)
		}
	}
	if done {
		why := proto.ReasonKO
		if e, ok := m.ref.(Ender); ok && e.Reason() >= 0 {
			why = e.Reason()
		}
		return m.finish(winner(m.ref.Winner()), why)
	}
	if m.cfg.TimeLimitTicks > 0 && m.tick >= m.cfg.TimeLimitTicks {
		return m.finish(winner(m.ref.Winner()), proto.ReasonTimeLimit)
	}
	return false
}

// readyAll: every fighter's game is set up. Until then no tick closes; past ReadyTicks the ones not ready lose.
func (m *Match) readyAll() bool {
	n := 0
	for _, f := range m.f {
		if f.ready {
			n++
		}
	}
	if n == len(m.f) {
		return true
	}
	if m.wait++; m.wait > m.cfg.ReadyTicks {
		w := 255
		if len(m.f) == 2 && n == 1 {
			w = 0
			if m.f[1].ready {
				w = 1
			}
		}
		m.finish(w, proto.ReasonDisconnect)
	}
	return false
}

func winner(w int) int {
	if w < 0 {
		return 255
	}
	return w
}

// otherOf is the winner when fighter i loses; with more than two fighters teams will decide, until then it is 255.
func otherOf(i, n int) int {
	if n == 2 {
		return 1 - i
	}
	return 255
}

func (m *Match) finish(win, reason int) bool {
	m.done = true
	m.Win, m.Why = win, reason
	m.checkEnds()
	fr := m.frame(proto.TResult, (&proto.Writer{}).U8(uint8(win)).U8(uint8(reason)))
	for _, f := range m.f {
		if !f.gone {
			f.send(fr)
		}
	}
	return true
}

func (m *Match) TickNumber() int { m.mu.Lock(); defer m.mu.Unlock(); return m.tick }
