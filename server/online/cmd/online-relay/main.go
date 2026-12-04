// Command online-relay joins one emulated game to the online server, standing in for Horizon Play's link: it talks
// to the server over WebSocket like a player, and to the game's mailbox through PCSX-Redux's web API and
// tools/dev/playtest/online_bridge.lua (OB.x: the server's frames in, the game's frames out). Used by
// tools/dev/playtest/online_battle.py live: two emulators, two relays, one server.
//
//	online-relay -server ws://127.0.0.1:8301/ws -emu 38101 -create room.txt -arena match.hex -log a.log
//	online-relay -server ws://127.0.0.1:8301/ws -emu 38102 -join room.txt -log b.log
//
// The creator writes the room code to its file, waits for the second member and sends TStartMatch with the arena
// (bytes +15..+101 of the match frame in -arena); the joiner waits for the file. Every frame either way is logged;
// the game's hashes as "hash TICK HASH" (the format of online_host.lua), its end as "end TICK winner W reason R".
// It exits after the server's TResult (and a second for the game's last frames).
package main

import (
	"context"
	"encoding/hex"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/coder/websocket"

	"dw1horizon/online/proto"
)

func main() {
	srv := flag.String("server", "ws://127.0.0.1:8300/ws", "the online server's WebSocket URL")
	emu := flag.Int("emu", 38090, "the emulator's web server port")
	create := flag.String("create", "", "create a room and write its code to this file")
	join := flag.String("join", "", "join the room whose code is in this file (waits for it)")
	arena := flag.String("arena", "", "with -create: a match.hex (TMatchStart v2) whose arena goes in TStartMatch")
	fighter := flag.String("fighter", "", "this player's partner: a 40-byte fighter record in hex, sent as TFighter before the room")
	logPath := flag.String("log", "", "log file (default stderr)")
	every := flag.Duration("every", 15*time.Millisecond, "how often the mailbox is polled")
	timeout := flag.Duration("timeout", 20*time.Minute, "give up after this long")
	flag.Parse()
	if (*create == "") == (*join == "") {
		log.Fatal("one of -create or -join")
	}
	var out io.Writer = os.Stderr
	if *logPath != "" {
		f, err := os.Create(*logPath)
		if err != nil {
			log.Fatal(err)
		}
		defer f.Close()
		out = f
	}
	lg := log.New(out, "", log.Lmicroseconds)
	ctx, cancel := context.WithTimeout(context.Background(), *timeout)
	defer cancel()
	if err := relay(ctx, lg, *srv, *emu, *create, *join, *arena, *fighter, *every); err != nil {
		lg.Printf("error %v", err)
		log.Fatal(err)
	}
}

type emulator struct {
	port int
	http *http.Client
}

// x hands the server's frames to the bridge and returns the game's, and whether the game is online (mailbox flag 1).
func (e emulator) x(ctx context.Context, in [][]byte) ([][]byte, bool, error) {
	hx := make([]string, len(in))
	for i, f := range in {
		hx[i] = hex.EncodeToString(f)
	}
	code := fmt.Sprintf(`return OB.x("%s")`, strings.Join(hx, ","))
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		fmt.Sprintf("http://127.0.0.1:%d/api/v1/lua/eval?code=%s", e.port, url.QueryEscape(code)), nil)
	if err != nil {
		return nil, false, err
	}
	resp, err := e.http.Do(req)
	if err != nil {
		return nil, false, err
	}
	defer resp.Body.Close()
	b, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, false, err
	}
	if resp.StatusCode != http.StatusOK {
		return nil, false, fmt.Errorf("emulator: %s: %s", resp.Status, b)
	}
	s := strings.TrimSpace(string(b))
	frames, flag, ok := strings.Cut(s, ";")
	if !ok {
		return nil, false, fmt.Errorf("emulator: %q (is online_bridge.lua loaded?)", s)
	}
	var got [][]byte
	for _, h := range strings.Split(frames, ",") {
		if h == "" {
			continue
		}
		f, err := hex.DecodeString(h)
		if err != nil {
			return nil, false, err
		}
		got = append(got, f)
	}
	return got, flag == "1", nil
}

func describe(f proto.Frame) string {
	r := &proto.Reader{B: f.Body}
	switch f.Type {
	case proto.THash:
		return fmt.Sprintf("hash %d %08x", r.U32(), r.U32())
	case proto.TEnd:
		return fmt.Sprintf("end %d winner %d reason %d", r.U32(), r.U8(), r.U8())
	case proto.TReady:
		return fmt.Sprintf("ready stamp %d", r.U32())
	case proto.TOrder:
		return fmt.Sprintf("order %04x", r.U32())
	case proto.TMatchStart:
		me, n, tps := r.U8(), r.U8(), r.U8()
		return fmt.Sprintf("matchstart me %d fighters %d tps %d seed %08x limit %d (%d bytes)", me, n, tps, r.U32(),
			r.U32(), len(f.Body))
	case proto.TDesync:
		return fmt.Sprintf("desync %d server %08x", r.U32(), r.U32())
	case proto.TResult:
		return fmt.Sprintf("result winner %d reason %d", r.U8(), r.U8())
	case proto.TRoomState:
		code := r.Str()
		return fmt.Sprintf("room %s members %d", code, r.U8())
	case proto.TError, proto.TReject:
		code := r.U8()
		return fmt.Sprintf("error %d %s", code, r.Str())
	}
	return fmt.Sprintf("type %d req %d %x", f.Type, f.Req, f.Body)
}

func relay(ctx context.Context, lg *log.Logger, srv string, port int, create, join, arena, fighter string, every time.Duration) error {
	var fight, own []byte
	if fighter != "" {
		b, err := hex.DecodeString(strings.TrimSpace(fighter))
		if err != nil || len(b) != proto.FighterLen {
			return fmt.Errorf("-fighter: not %d bytes of hex", proto.FighterLen)
		}
		own = b
	}
	if arena != "" {
		b, err := os.ReadFile(arena)
		if err != nil {
			return err
		}
		m, err := hex.DecodeString(strings.TrimSpace(string(b)))
		if err != nil || len(m) != 15+proto.ArenaLen {
			return fmt.Errorf("%s: not a TMatchStart v2", arena)
		}
		fight = m[15:]
	}
	c, _, err := websocket.Dial(ctx, srv, nil)
	if err != nil {
		return err
	}
	defer c.CloseNow()
	send := func(f proto.Frame) error { return c.Write(ctx, websocket.MessageBinary, f.Encode()) }
	recv := make(chan proto.Frame, 4096)
	go func() {
		defer close(recv)
		for {
			_, b, err := c.Read(ctx)
			if err != nil {
				lg.Printf("closed %v", err)
				return
			}
			f, err := proto.Decode(b)
			if err != nil {
				lg.Printf("bad frame %x", b)
				continue
			}
			recv <- f
		}
	}()
	key := make([]byte, 16)
	copy(key, fmt.Sprintf("relay-%d", port))
	if err := send(proto.Frame{Type: proto.THello, Req: 1, Body: (&proto.Writer{}).Str("dev").Bytes(key).B}); err != nil {
		return err
	}
	if own != nil { // the partner this player brings (the game's lobby sends it the same way, dget.c olFighter)
		if err := send(proto.Frame{Type: proto.TFighter, Req: 5, Body: own}); err != nil {
			return err
		}
	}
	if create != "" {
		if err := send(proto.Frame{Type: proto.TCreateRoom, Req: 2}); err != nil {
			return err
		}
	} else {
		var code []byte
		for len(code) == 0 {
			code, _ = os.ReadFile(join)
			if len(code) == 0 {
				select {
				case <-ctx.Done():
					return ctx.Err()
				case <-time.After(200 * time.Millisecond):
				}
			}
		}
		if err := send(proto.Frame{Type: proto.TJoinRoom, Req: 3, Body: (&proto.Writer{}).Str(strings.TrimSpace(string(code))).B}); err != nil {
			return err
		}
	}
	em := emulator{port: port, http: &http.Client{Timeout: 5 * time.Second}}
	var toGame [][]byte
	var ended time.Time
	started, online := false, false
	tticks, polls, padTicks, orders := 0, 0, [2]int{}, 0
	tk := time.NewTicker(every)
	defer tk.Stop()
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case f, ok := <-recv:
			if !ok {
				if !ended.IsZero() {
					return nil
				}
				return fmt.Errorf("the server closed the connection")
			}
			switch f.Type {
			case proto.TTick:
				tticks++
				r := &proto.Reader{B: f.Body}
				r.U32()
				for i, n := 0, int(r.U8()); i < n && i < 2; i++ {
					if r.U32() != 0 {
						padTicks[i]++
					}
				}
				toGame = append(toGame, f.Encode())
				continue
			case proto.TMatchStart, proto.TDesync, proto.TResult:
				toGame = append(toGame, f.Encode())
			case proto.TRoomCreated:
				code := (&proto.Reader{B: f.Body}).Str()
				if err := os.WriteFile(create, []byte(code+"\n"), 0o644); err != nil {
					return err
				}
				lg.Printf("room created %s", code)
				continue
			case proto.TRoomState:
				r := &proto.Reader{B: f.Body}
				r.Str()
				if create != "" && r.U8() == 2 && !started {
					started = true
					if err := send(proto.Frame{Type: proto.TStartMatch, Req: 4, Body: fight}); err != nil {
						return err
					}
					lg.Printf("start match (%d bytes of arena)", len(fight))
				}
			}
			lg.Printf("server %s", describe(f))
			if f.Type == proto.TResult {
				ended = time.Now()
			}
		case <-tk.C:
			polls++
			// the frames go in the URL, and PCSX-Redux's web server answers 404 to a request line over about 255
			// bytes: up to 200 hex digits a call (a TMatchStart, 202, goes alone)
			n, size := 0, 0
			for n < len(toGame) && (n == 0 || size+1+2*len(toGame[n]) <= 200) {
				size += 1 + 2*len(toGame[n])
				n++
			}
			in := toGame[:n]
			toGame = toGame[n:]
			got, on, err := em.x(ctx, in)
			if err != nil {
				return err
			}
			if on != online {
				online = on
				lg.Printf("game online %v (ticks from the server so far %d)", on, tticks)
			}
			for _, b := range got {
				f, err := proto.Decode(b)
				if err != nil {
					lg.Printf("game bad frame %x", b)
					continue
				}
				if f.Type != proto.TOrder {
					lg.Printf("game %s", describe(f))
				} else {
					orders++
				}
				if err := c.Write(ctx, websocket.MessageBinary, b); err != nil {
					return err
				}
			}
			if !ended.IsZero() && time.Since(ended) > 2*time.Second {
				lg.Printf("done: %d ticks from the server, %d polls, %d orders sent, ticks with a pad pressed: fighter 0 %d, fighter 1 %d",
					tticks, polls, orders, padTicks[0], padTicks[1])
				c.Close(websocket.StatusNormalClosure, "done")
				return nil
			}
		}
	}
}
