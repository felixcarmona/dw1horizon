// online-load: a load test of the online battles server. It starts the server as its own process (Linux: its CPU and
// memory are read from /proc), then plays N matches at once with real WebSocket clients, two per match, the way the
// game does: hello, create a room, join it, start, then every tick from the server is answered with the hash of that
// tick and, now and then, a new pad state. It reports the server's CPU and memory, and what the clients saw: ticks per
// second, the longest gap between two ticks, desyncs.
//
//	go build -o /tmp/online-server ./cmd/online-server
//	go run ./cmd/online-load -server /tmp/online-server -matches 200 -tps 20 -duration 30s
//	go run ./cmd/online-load -server /tmp/online-server -referee-dir DIR   # the real combat module (b2p.wasm, b2p.img)
//
// With the stand-in referee the clients compute its hash and send it, so the server's comparison is exercised and a
// desync is a failure. With the real module the clients do not run the fight, so they send no hashes.
package main

import (
	"bufio"
	"context"
	"crypto/rand"
	"encoding/binary"
	"flag"
	"fmt"
	"hash/fnv"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"dw1horizon/online/proto"
	"dw1horizon/online/server"

	"github.com/coder/websocket"
)

type stats struct {
	ticks, desyncs, results, errors atomic.Int64
	mu                              sync.Mutex
	gaps                            []time.Duration // the longest gap between two ticks, per client
}

func main() {
	bin := flag.String("server", "", "the online-server binary")
	matches := flag.Int("matches", 200, "matches at once")
	tps := flag.Int("tps", 20, "ticks per second")
	dur := flag.Duration("duration", 30*time.Second, "how long the matches run once all have started")
	refDir := flag.String("referee-dir", "", "the real combat module's folder (b2p.wasm, b2p.img); empty: the stand-in referee")
	port := flag.Int("port", 18500, "the server's port (127.0.0.1)")
	flag.Parse()
	if *bin == "" {
		log.Fatal("-server is needed")
	}
	addr := fmt.Sprintf("127.0.0.1:%d", *port)
	args := []string{"-addr", addr, "-tps", strconv.Itoa(*tps), "-max-per-addr", "0", "-time-limit", "0"}
	if *refDir != "" {
		args = append(args, "-referee-dir", *refDir, "-referee-loop")
	} else {
		args = append(args, "-test-referee-ticks", strconv.Itoa(int((*dur+time.Minute).Seconds())**tps))
	}
	cmd := exec.Command(*bin, args...)
	cmd.Stderr = os.Stderr
	if err := cmd.Start(); err != nil {
		log.Fatal(err)
	}
	stopServer := func() { cmd.Process.Kill(); cmd.Wait() } // (os.Exit and log.Fatal skip defers)
	defer stopServer()
	pid := cmd.Process.Pid
	for i := 0; ; i++ {
		if c, err := net.Dial("tcp", addr); err == nil {
			c.Close()
			break
		}
		if i > 100 {
			stopServer()
			log.Fatal("the server did not start")
		}
		time.Sleep(50 * time.Millisecond)
	}
	idle := rss(pid)

	st := &stats{}
	ctx, cancel := context.WithCancel(context.Background())
	var wg sync.WaitGroup
	var started atomic.Int64
	t0 := time.Now()
	for i := 0; i < *matches; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := match(ctx, "ws://"+addr+"/ws", *refDir == "", st, &started); err != nil && ctx.Err() == nil {
				st.errors.Add(1)
				log.Printf("match: %v", err)
			}
		}()
		if i%20 == 19 {
			time.Sleep(100 * time.Millisecond) // not all at once
		}
	}
	for started.Load() < int64(*matches) && time.Since(t0) < time.Minute {
		time.Sleep(20 * time.Millisecond)
	}
	ramp := time.Since(t0)
	if started.Load() < int64(*matches) {
		log.Printf("only %d of %d matches started", started.Load(), *matches)
	}
	// the measured window: all matches running
	c0, w0, tk0 := cpu(pid), time.Now(), st.ticks.Load()
	peak := int64(0)
	for time.Since(w0) < *dur {
		time.Sleep(time.Second)
		if r := rss(pid); r > peak {
			peak = r
		}
	}
	c1, w1, tk1 := cpu(pid), time.Now(), st.ticks.Load()
	metrics := scrape("http://" + addr + "/metrics")
	cancel()
	wg.Wait()

	wall := w1.Sub(w0).Seconds()
	st.mu.Lock()
	sort.Slice(st.gaps, func(i, j int) bool { return st.gaps[i] < st.gaps[j] })
	pct := func(p float64) time.Duration {
		if len(st.gaps) == 0 {
			return 0
		}
		return st.gaps[int(p*float64(len(st.gaps)-1))]
	}
	ref := "stand-in (hash checked by the clients)"
	if *refDir != "" {
		ref = "real combat module (wazero), restarted when its fight ends"
	}
	fmt.Printf("referee: %s\n", ref)
	fmt.Printf("matches: %d started in %.1f s, %d clients, %d ticks/s each, measured for %.0f s\n", started.Load(), ramp.Seconds(), 2*started.Load(), *tps, wall)
	fmt.Printf("server CPU: %.1f %% of one core (%.2f cores)\n", 100*(c1-c0)/wall, (c1-c0)/wall)
	fmt.Printf("server memory: %.0f MB at rest, %.0f MB peak RSS while running\n", float64(idle)/1024, float64(peak)/1024)
	fmt.Printf("client ticks: %.0f a second in all (expected %d)\n", float64(tk1-tk0)/wall, 2*int(started.Load())**tps)
	fmt.Printf("longest gap between two ticks, per client: median %v, p99 %v, max %v (a tick every %v)\n",
		pct(0.5).Round(time.Millisecond), pct(0.99).Round(time.Millisecond), pct(1).Round(time.Millisecond), time.Second/time.Duration(*tps))
	fmt.Printf("desyncs %d, results %d, client errors %d\n", st.desyncs.Load(), st.results.Load(), st.errors.Load())
	for _, k := range []string{"online_connections_dropped_total", "online_ticks_total", "online_matches_total"} {
		fmt.Printf("%s %s\n", k, metrics[k])
	}
	st.mu.Unlock()
	if st.errors.Load() > 0 || (*refDir == "" && st.desyncs.Load() > 0) || started.Load() < int64(*matches) {
		stopServer()
		os.Exit(1)
	}
}

type client struct {
	c   *websocket.Conn
	ctx context.Context
	n   int // which fighter's pads
}

func dial(ctx context.Context, url string) (*client, error) {
	c, _, err := websocket.Dial(ctx, url, nil)
	if err != nil {
		return nil, err
	}
	c.SetReadLimit(1 << 16)
	cl := &client{c: c, ctx: ctx}
	key := make([]byte, 16)
	rand.Read(key)
	if err := cl.send(proto.THello, 1, (&proto.Writer{}).Str("dev").Bytes(key)); err != nil {
		return nil, err
	}
	if _, err := cl.wait(proto.TWelcome); err != nil {
		return nil, err
	}
	return cl, nil
}

func (cl *client) send(t uint8, req uint16, w *proto.Writer) error {
	return cl.c.Write(cl.ctx, websocket.MessageBinary, proto.Frame{Type: t, Req: req, Body: w.B}.Encode())
}

func (cl *client) read() (proto.Frame, error) {
	_, b, err := cl.c.Read(cl.ctx)
	if err != nil {
		return proto.Frame{}, err
	}
	return proto.Decode(b)
}

func (cl *client) wait(t uint8) (proto.Frame, error) {
	for {
		f, err := cl.read()
		if err != nil {
			return f, err
		}
		if f.Type == t {
			return f, nil
		}
		if f.Type == proto.TError || f.Type == proto.TReject {
			return f, fmt.Errorf("server said %d %v", f.Type, f.Body)
		}
	}
}

func match(ctx context.Context, url string, hashes bool, st *stats, started *atomic.Int64) error {
	a, err := dial(ctx, url)
	if err != nil {
		return err
	}
	defer a.c.CloseNow()
	if err := a.send(proto.TCreateRoom, 2, &proto.Writer{}); err != nil {
		return err
	}
	f, err := a.wait(proto.TRoomCreated)
	if err != nil {
		return err
	}
	code := (&proto.Reader{B: f.Body}).Str()
	b, err := dial(ctx, url)
	if err != nil {
		return err
	}
	defer b.c.CloseNow()
	if err := b.send(proto.TJoinRoom, 3, (&proto.Writer{}).Str(code)); err != nil {
		return err
	}
	for { // A sees the room full
		f, err := a.wait(proto.TRoomState)
		if err != nil {
			return err
		}
		r := &proto.Reader{B: f.Body}
		r.Str()
		if r.U8() == 2 {
			break
		}
	}
	if err := a.send(proto.TStartMatch, 4, &proto.Writer{}); err != nil {
		return err
	}
	started.Add(1)
	errs := make(chan error, 2)
	b.n = 3
	for _, cl := range []*client{a, b} {
		go func() { errs <- cl.fight(hashes, st) }()
	}
	err = <-errs
	if err == nil {
		err = <-errs
	}
	return err
}

// fight: every tick answered with its hash (the stand-in referee's) and, every 25 ticks, a new pad state
func (cl *client) fight(hashes bool, st *stats) error {
	h := uint32(2166136261)
	var last time.Time
	var gap time.Duration
	defer func() {
		st.mu.Lock()
		st.gaps = append(st.gaps, gap)
		st.mu.Unlock()
	}()
	for {
		f, err := cl.read()
		if err != nil {
			if cl.ctx.Err() != nil {
				return nil
			}
			return err
		}
		switch f.Type {
		case proto.TTick:
			now := time.Now()
			if !last.IsZero() && now.Sub(last) > gap {
				gap = now.Sub(last)
			}
			last = now
			st.ticks.Add(1)
			r := &proto.Reader{B: f.Body}
			tick, n := r.U32(), int(r.U8())
			hf := fnv.New32a()
			var b [4]byte
			binary.BigEndian.PutUint32(b[:], h)
			hf.Write(b[:])
			for i := 0; i < n; i++ {
				binary.BigEndian.PutUint32(b[:], r.U32())
				hf.Write(b[:])
			}
			h = hf.Sum32()
			if hashes {
				if err := cl.send(proto.THash, 0, (&proto.Writer{}).U32(tick).U32(h)); err != nil {
					return err
				}
			}
			if tick%25 == 0 {
				pad := server.Pads[(int(tick)/25+cl.n)%len(server.Pads)]
				if err := cl.send(proto.TOrder, 0, (&proto.Writer{}).U32(pad)); err != nil {
					return err
				}
			}
		case proto.TDesync:
			st.desyncs.Add(1)
		case proto.TResult:
			st.results.Add(1)
		}
	}
}

// cpu: the process's user and system time in seconds (/proc/PID/stat, in clock ticks of 1/100 s)
func cpu(pid int) float64 {
	b, err := os.ReadFile(fmt.Sprintf("/proc/%d/stat", pid))
	if err != nil {
		return 0
	}
	s := string(b)
	f := strings.Fields(s[strings.LastIndexByte(s, ')')+2:])
	u, _ := strconv.ParseFloat(f[11], 64)
	k, _ := strconv.ParseFloat(f[12], 64)
	return (u + k) / 100
}

// rss: the process's resident memory in KB
func rss(pid int) int64 {
	f, err := os.Open(fmt.Sprintf("/proc/%d/status", pid))
	if err != nil {
		return 0
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		if v, ok := strings.CutPrefix(sc.Text(), "VmRSS:"); ok {
			n, _ := strconv.ParseInt(strings.Fields(v)[0], 10, 64)
			return n
		}
	}
	return 0
}

func scrape(url string) map[string]string {
	m := map[string]string{}
	resp, err := http.Get(url)
	if err != nil {
		return m
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	for _, l := range strings.Split(string(b), "\n") {
		if p := strings.Fields(l); len(p) == 2 && !strings.HasPrefix(l, "#") {
			m[p[0]] = p[1]
		}
	}
	return m
}
