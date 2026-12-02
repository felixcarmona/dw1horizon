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
}

type fighter struct {
	send        func([]byte)
	pad         uint32
	gone        bool
	goneSince   int
	surrendered bool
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
	m := &Match{cfg: cfg, ref: ref, hist: map[int]uint32{}, tf: map[int][]byte{}}
	for _, s := range sends {
		m.f = append(m.f, &fighter{send: s})
	}
	return m
}

func (m *Match) frame(t uint8, w *proto.Writer) []byte {
	return proto.Frame{Type: t, Body: w.B}.Encode()
}

func (m *Match) startBody(i int) *proto.Writer {
	return (&proto.Writer{}).U8(uint8(i)).U8(uint8(len(m.f))).U8(uint8(m.cfg.TicksPerSecond)).U32(m.cfg.Seed).
		U32(uint32(m.cfg.TimeLimitTicks))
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
		m.f[i].pad = pad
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
		return m.finish(winner(m.ref.Winner()), proto.ReasonKO)
	}
	if m.cfg.TimeLimitTicks > 0 && m.tick >= m.cfg.TimeLimitTicks {
		return m.finish(winner(m.ref.Winner()), proto.ReasonTimeLimit)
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
	fr := m.frame(proto.TResult, (&proto.Writer{}).U8(uint8(win)).U8(uint8(reason)))
	for _, f := range m.f {
		if !f.gone {
			f.send(fr)
		}
	}
	return true
}

func (m *Match) TickNumber() int { m.mu.Lock(); defer m.mu.Unlock(); return m.tick }
