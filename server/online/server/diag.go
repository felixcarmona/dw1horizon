package server

import (
	"crypto/rand"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

// Diagnostics uploads (docs/player.md, "Screenshot and diagnostics"): the player's DIAGNOSTICS card posts its zip to
// /diag and shows the short id this answers, which the player quotes in a bug report. The file is kept as ID.zip in
// DiagDir and never served back: read it on the machine. Nothing about the sender is stored: the address is used
// only for the hourly limit and is kept in memory.

// DiagOptions: all off while Dir is empty (the path answers 404).
type DiagOptions struct {
	Dir      string // folder for the uploads (made if missing)
	MaxBytes int64  // one upload at most (0: 64 MiB)
	MaxTotal int64  // the folder at most; a full folder refuses uploads (0: 4 GiB)
	PerHour  int    // uploads from one address in an hour (0: 6)
}

const diagAlphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789" // no 0 O 1 I L, as the room codes
const diagIDLen = 6

type diagStore struct {
	opt    DiagOptions
	header string // the proxy's header with the client's address ("" none)
	logf   func(format string, args ...any)
	mu     sync.Mutex
	recent map[string][]time.Time
	total  int64 // bytes in the folder
	now    func() time.Time
}

func newDiagStore(opt DiagOptions, header string, logf func(string, ...any)) *diagStore {
	if opt.MaxBytes == 0 {
		opt.MaxBytes = 64 << 20
	}
	if opt.MaxTotal == 0 {
		opt.MaxTotal = 4 << 30
	}
	if opt.PerHour == 0 {
		opt.PerHour = 6
	}
	d := &diagStore{opt: opt, header: header, logf: logf, recent: map[string][]time.Time{}, now: time.Now}
	if opt.Dir != "" {
		if err := os.MkdirAll(opt.Dir, 0o700); err != nil {
			logf("diag: %v", err)
		}
		d.total = d.used()
	}
	return d
}

// used: the bytes in the folder now
func (d *diagStore) used() int64 {
	var n int64
	if es, err := os.ReadDir(d.opt.Dir); err == nil {
		for _, e := range es {
			if fi, err := e.Info(); err == nil && !fi.IsDir() {
				n += fi.Size()
			}
		}
	}
	return n
}

func (d *diagStore) addr(r *http.Request) string {
	if d.header != "" {
		if v := strings.TrimSpace(r.Header.Get(d.header)); v != "" {
			return v
		}
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

// admit: one more upload from addr within the hourly limit?
func (d *diagStore) admit(addr string) bool {
	d.mu.Lock()
	defer d.mu.Unlock()
	now := d.now()
	keep := d.recent[addr][:0]
	for _, t := range d.recent[addr] {
		if now.Sub(t) < time.Hour {
			keep = append(keep, t)
		}
	}
	if len(keep) >= d.opt.PerHour {
		d.recent[addr] = keep
		return false
	}
	d.recent[addr] = append(keep, now)
	if len(d.recent) > 50000 { // addresses whose hour has passed
		for a, ts := range d.recent {
			if len(ts) == 0 || now.Sub(ts[len(ts)-1]) >= time.Hour {
				delete(d.recent, a)
			}
		}
	}
	return true
}

func diagNewID() (string, error) {
	b := make([]byte, diagIDLen)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	for i := range b {
		b[i] = diagAlphabet[int(b[i])%len(diagAlphabet)]
	}
	return string(b), nil
}

func (d *diagStore) handle(w http.ResponseWriter, r *http.Request) {
	if d.opt.Dir == "" {
		http.NotFound(w, r)
		return
	}
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "POST a diagnostics zip", http.StatusMethodNotAllowed)
		return
	}
	if r.ContentLength > d.opt.MaxBytes {
		http.Error(w, "too large", http.StatusRequestEntityTooLarge)
		return
	}
	d.mu.Lock()
	if d.total >= d.opt.MaxTotal {
		d.total = d.used() // (files may have been deleted since)
	}
	full := d.total >= d.opt.MaxTotal
	d.mu.Unlock()
	if full {
		http.Error(w, "the diagnostics store is full", http.StatusInsufficientStorage)
		return
	}
	if !d.admit(d.addr(r)) {
		http.Error(w, "too many uploads, try later", http.StatusTooManyRequests)
		return
	}
	tmp, err := os.CreateTemp(d.opt.Dir, ".upload-*")
	if err != nil {
		d.logf("diag: %v", err)
		http.Error(w, "cannot store", http.StatusInternalServerError)
		return
	}
	defer os.Remove(tmp.Name()) // (gone already once renamed)
	n, err := io.Copy(tmp, http.MaxBytesReader(w, r.Body, d.opt.MaxBytes))
	if cerr := tmp.Close(); err == nil {
		err = cerr
	}
	if err != nil {
		var tooBig *http.MaxBytesError
		if errors.As(err, &tooBig) {
			http.Error(w, "too large", http.StatusRequestEntityTooLarge)
		} else {
			http.Error(w, "upload cut short", http.StatusBadRequest)
		}
		return
	}
	if !isZip(tmp.Name(), n) {
		http.Error(w, "not a diagnostics zip", http.StatusBadRequest)
		return
	}
	for try := 0; try < 20; try++ {
		id, err := diagNewID()
		if err != nil {
			break
		}
		dst := filepath.Join(d.opt.Dir, id+".zip")
		if err := os.Link(tmp.Name(), dst); err != nil { // (a link fails on a name in use; a rename would replace it)
			if os.IsExist(err) {
				continue
			}
			d.logf("diag: %v", err)
			break
		}
		d.mu.Lock()
		d.total += n
		d.mu.Unlock()
		d.logf("diag: %s stored, %d KB, player %q", id, n/1024, cleanHeader(r.Header.Get("X-Horizon-Version")))
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		fmt.Fprintln(w, id)
		return
	}
	http.Error(w, "cannot store", http.StatusInternalServerError)
}

// isZip: a zip's first local file header, and a size worth keeping
func isZip(path string, n int64) bool {
	if n < 100 {
		return false
	}
	f, err := os.Open(path)
	if err != nil {
		return false
	}
	defer f.Close()
	var sig [4]byte
	if _, err := io.ReadFull(f, sig[:]); err != nil {
		return false
	}
	return sig == [4]byte{'P', 'K', 3, 4}
}

// cleanHeader: a header's value fit for a log line
func cleanHeader(v string) string {
	if len(v) > 40 {
		v = v[:40]
	}
	return strings.Map(func(r rune) rune {
		if r < 0x20 || r > 0x7e {
			return '?'
		}
		return r
	}, v)
}
