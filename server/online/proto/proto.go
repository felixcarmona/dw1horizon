// Package proto is the wire format between the player and the online server.
//
// A frame is one binary WebSocket message: version byte, type byte, request id
// (u16, 0 for events), then the fields of the type. Strings and byte slices are
// a u16 length and the bytes. The format is versioned: a frame with another
// version byte is refused.
package proto

import (
	"encoding/binary"
	"errors"
)

const Version = 1

// Message types. Client to server: 1-63. Server to client: 64-127.
const (
	THello = 1 // client version string, install key (16 bytes)
	// TCreateRoom: nothing, or (added 2026-12-03, an optional body: older servers ignore it) the room's map, a screen
	// (u16): its fights must be on that screen, and a server refuses a map its referee package holds no kit for
	// (ErrNoMap).
	TCreateRoom = 2
	TJoinRoom   = 3 // room code
	TLeaveRoom  = 4 // -
	// TStartMatch: the room's first member, when the room is full. Body: nothing (a test fight with no game), or the
	// fight (ArenaLen bytes): screen u16, the arena's half sizes x, z u16, then two 40-byte fighter records, as bytes
	// +15..+101 of the game's TMatchStart (docs/handoff/online-battles-plan.md, "TMatchStart v2"). With a fight the
	// match waits for every fighter's TReady before it closes tick 1.
	TStartMatch = 5
	TOrder      = 6 // pad word (u32): this fighter's controller from now on (a state, not an event)
	THash       = 7 // tick (u32), hash of the client's combat state at that tick (u32)
	TSurrender  = 8 // -
	// TEnd: tick (u32), winner (u8, 255 = draw), reason (u8, Reason*): the game's own decision (KO or tick limit,
	// higher HP share wins). The server compares it with its referee's.
	TEnd = 9
	// TReady: the game has set the fight up from TMatchStart and hashed tick 0 (sent after THash 0); tick 1 can run.
	// Body: the battle stamp (u32, optional): the build's hash of the combat code (docs/handoff/online-battles-plan.md,
	// "Version gate"). A server whose referee has a stamp ends the match with ReasonVersion when it differs or is absent.
	TReady = 10
	// TFighter (added 2026-12-03): the player's partner as it walks into a fight, a 40-byte fighter record (the game's,
	// TMatchStart's from byte 21: species, place left 0, stats, techniques, their priorities, discipline, team), sent
	// with each room command. A TStartMatch fight takes its screen, half sizes and places from the creator's fight and
	// each fighter's species, stats and techniques from its player's last TFighter (fighter 0 the room's creator); a
	// server with a referee package refuses one its partners do not allow (ErrBadFighter).
	TFighter = 11

	TWelcome     = 64 // user id string
	TReject      = 65 // reason code (u8), text
	TRoomCreated = 66 // room code, then the room's map (u16) when it has one
	// TRoomState: room code, member count (u8), then each member id, then the room's map (u16) when it has one (at the
	// end, so readers that stop after the members keep working); sent on every change (event, req 0, or the reply to a join)
	TRoomState = 67
	TError     = 68 // error code (u8), text; the reply to a failed command
	TLeftRoom  = 69 // reply to a leave

	// TMatchStart: your fighter index (u8), fighters (u8), ticks per second (u8), random seed (u32), then (added
	// 2026-12-02, at the end so older readers that check only the first 11 bytes keep working) the time limit in ticks
	// (u32, 0 = none): when the match reaches that tick the server ends it with ReasonTimeLimit. Sent again, with the
	// ticks the server still keeps, to a fighter that reconnects.
	// With a fight in TStartMatch the body goes on with it (ArenaLen bytes): the game's TMatchStart version 2, 101
	// bytes in all.
	TMatchStart = 70
	TTick       = 71 // tick (u32), fighters (u8), one pad word (u32) each: the server closed this tick; every client runs it
	TDesync     = 72 // tick (u32), the server's hash (u32): the client's hash for that tick differed
	TResult     = 73 // winner (u8, 255 = draw), reason (u8, Reason*)
)

// ArenaLen is the fight's description in TStartMatch and at the end of TMatchStart: screen, half sizes, 2 fighters.
const ArenaLen = 6 + 2*FighterLen

// FighterLen is one fighter record (TFighter, and each fighter of a fight).
const FighterLen = 40

// PadMask: the pad bits a fighter may send (TOrder): the d-pad and the four face buttons of pad 1. START, SELECT, the
// shoulder buttons and the second pad are stripped (START opens the module's pause screen, which traps).
const PadMask = 0xF0F0

// Reject and error codes.
const (
	RejectVersion = 1 // client too old; the text is the minimum version
	ErrNoHello    = 10
	ErrNoRoom     = 11
	ErrRoomFull   = 12
	ErrInRoom     = 13
	ErrNotInRoom  = 14
	ErrBadFrame   = 15
	ErrNotFull    = 16
	ErrNotOwner   = 17
	ErrNoMatch    = 18
	ErrInMatch    = 19
	ErrClosed     = 20 // the server is closed for new matches (maintenance or shutting down); running ones finish
	ErrTooMany    = 21 // the server's room limit is reached
	ErrNoMap      = 22 // the room's map has no kit in the referee package, or a TStartMatch fight is on another screen
	ErrBadFighter = 23 // a TFighter the server refuses (the text says why), or a fight with a fighter that sent none
)

// Result reasons.
const (
	ReasonKO         = 0
	ReasonSurrender  = 1
	ReasonDisconnect = 2
	ReasonTimeLimit  = 3
	ReasonVersion    = 4 // a game's battle stamp is not the referee's (TReady): nobody wins
)

type Frame struct {
	Type uint8
	Req  uint16
	Body []byte
}

var ErrFrame = errors.New("bad frame")

func (f Frame) Encode() []byte {
	b := make([]byte, 0, 4+len(f.Body))
	b = append(b, Version, f.Type)
	b = binary.BigEndian.AppendUint16(b, f.Req)
	return append(b, f.Body...)
}

func Decode(b []byte) (Frame, error) {
	if len(b) < 4 || b[0] != Version {
		return Frame{}, ErrFrame
	}
	return Frame{Type: b[1], Req: binary.BigEndian.Uint16(b[2:4]), Body: b[4:]}, nil
}

// Writer builds a body.
type Writer struct{ B []byte }

func (w *Writer) U8(v uint8) *Writer { w.B = append(w.B, v); return w }
func (w *Writer) U16(v uint16) *Writer {
	w.B = binary.BigEndian.AppendUint16(w.B, v)
	return w
}
func (w *Writer) U32(v uint32) *Writer {
	w.B = binary.BigEndian.AppendUint32(w.B, v)
	return w
}
func (w *Writer) Bytes(v []byte) *Writer {
	w.B = binary.BigEndian.AppendUint16(w.B, uint16(len(v)))
	w.B = append(w.B, v...)
	return w
}
func (w *Writer) Str(v string) *Writer { return w.Bytes([]byte(v)) }

// Reader reads a body; the first error sticks and every later read returns zero values.
type Reader struct {
	B   []byte
	Err error
}

func (r *Reader) U8() uint8 {
	if r.Err != nil || len(r.B) < 1 {
		r.Err = ErrFrame
		return 0
	}
	v := r.B[0]
	r.B = r.B[1:]
	return v
}
func (r *Reader) U16() uint16 {
	if r.Err != nil || len(r.B) < 2 {
		r.Err = ErrFrame
		return 0
	}
	v := binary.BigEndian.Uint16(r.B)
	r.B = r.B[2:]
	return v
}
func (r *Reader) U32() uint32 {
	if r.Err != nil || len(r.B) < 4 {
		r.Err = ErrFrame
		return 0
	}
	v := binary.BigEndian.Uint32(r.B)
	r.B = r.B[4:]
	return v
}
func (r *Reader) Bytes() []byte {
	if r.Err != nil || len(r.B) < 2 {
		r.Err = ErrFrame
		return nil
	}
	n := int(binary.BigEndian.Uint16(r.B))
	if len(r.B) < 2+n {
		r.Err = ErrFrame
		return nil
	}
	v := r.B[2 : 2+n]
	r.B = r.B[2+n:]
	return v
}
func (r *Reader) Str() string { return string(r.Bytes()) }
