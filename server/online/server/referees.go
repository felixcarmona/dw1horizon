package server

import (
	"context"
	"hash/fnv"

	"dw1horizon/online/match"
	"dw1horizon/online/referee"
)

// CountRef is a stand-in referee for client tests, staging without the combat module and load tests: the fight
// ends after Ticks ticks (0: never; the time limit ends it), fighter 0 wins, and the hash is the FNV-1a of the
// tick number and every pad so far, which a scripted client can compute too.
type CountRef struct {
	Ticks, n int
	h        uint32
}

func NewCountRef(ticks int) *CountRef { return &CountRef{Ticks: ticks, h: 2166136261} }

func (r *CountRef) Step(pads []uint32) (bool, error) {
	r.n++
	f := fnv.New32a()
	b := []byte{byte(r.h >> 24), byte(r.h >> 16), byte(r.h >> 8), byte(r.h)}
	for _, p := range pads {
		b = append(b, byte(p>>24), byte(p>>16), byte(p>>8), byte(p))
	}
	f.Write(b)
	r.h = f.Sum32()
	return r.Ticks > 0 && r.n >= r.Ticks, nil
}
func (r *CountRef) Hash() uint32 { return r.h }
func (r *CountRef) Winner() int  { return 0 }

// LoopFight is the real combat module that starts its fight again from the image each time it ends, so a load
// test can keep a referee busy for longer than the one recorded fight (46 ticks). Restarts counts them.
type LoopFight struct {
	Mod      *referee.Module
	Img      []byte
	Ctx      context.Context
	f        *referee.Fight
	Restarts int
}

func (l *LoopFight) Step(pads []uint32) (bool, error) {
	if l.f == nil {
		f, err := l.Mod.NewFight(l.Ctx, l.Img)
		if err != nil {
			return true, err
		}
		l.f = f
	}
	done, err := l.f.Step(pads)
	if err != nil {
		return true, err
	}
	if done {
		l.f.Close()
		l.f = nil
		l.Restarts++
	}
	return false, nil
}

func (l *LoopFight) Hash() uint32 {
	if l.f == nil {
		return 0
	}
	return l.f.Hash()
}
func (l *LoopFight) Winner() int { return -1 }
func (l *LoopFight) Close() {
	if l.f != nil {
		l.f.Close()
	}
}

// Pads: pad words the load test sends (none, a direction, one face button). Not START or SELECT: an arbitrary word
// (START among others) makes the combat module trap in its pause screen (an integer divide by zero in
// renderOverworldItem, found 2026-12-02), which ends the match; the server does not filter pads yet.
var Pads = []uint32{0, 0x10, 0x20, 0x40, 0x80, 0x1000, 0x2000, 0x4000, 0x8000}

var _ match.Referee = (*CountRef)(nil)
var _ match.Referee = (*LoopFight)(nil)
