package server

import (
	"bytes"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func (r *srv) post(t *testing.T, path string, body []byte) (int, string) {
	t.Helper()
	resp, err := r.httpClient().Post(r.url(path), "application/zip", bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, strings.TrimSpace(string(b))
}

func zipLike(n int, fill byte) []byte {
	b := bytes.Repeat([]byte{fill}, n)
	copy(b, "PK\x03\x04")
	return b
}

func TestDiagUpload(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "diag")
	r := start(t, Options{Diag: DiagOptions{Dir: dir, MaxBytes: 1 << 20, PerHour: 3}})
	want := zipLike(300000, 7)
	code, id := r.post(t, "/diag", want)
	if code != 200 || len(id) != diagIDLen || strings.Trim(id, diagAlphabet) != "" {
		t.Fatalf("upload: %d %q", code, id)
	}
	got, err := os.ReadFile(filepath.Join(dir, id+".zip"))
	if err != nil || !bytes.Equal(got, want) {
		t.Fatalf("stored file differs (%v, %d bytes)", err, len(got))
	}
	code2, id2 := r.post(t, "/diag", zipLike(500, 8))
	if code2 != 200 || id2 == id {
		t.Errorf("second upload: %d %q", code2, id2)
	}
	if code, _ := r.get(t, "/diag"); code != http.StatusMethodNotAllowed {
		t.Errorf("GET: %d", code)
	}
	if code, _ := r.get(t, "/diag/"+id+".zip"); code != 404 {
		t.Errorf("a stored file is served: %d", code)
	}
	if code, _ := r.post(t, "/diag", []byte(strings.Repeat("not a zip ", 50))); code != http.StatusBadRequest {
		t.Errorf("not a zip: %d", code)
	}
	if code, _ := r.post(t, "/diag", zipLike(2<<20, 1)); code != http.StatusRequestEntityTooLarge {
		t.Errorf("too large: %d", code)
	}
	// three uploads from this address this hour (the one that was no zip counts): the next is refused
	if code, _ := r.post(t, "/diag", zipLike(500, 9)); code != http.StatusTooManyRequests {
		t.Errorf("over the hourly limit: %d", code)
	}
	es, _ := os.ReadDir(dir)
	if len(es) != 2 {
		t.Errorf("%d files in the folder, want the 2 stored", len(es))
	}
}

func TestDiagFullAndOff(t *testing.T) {
	dir := t.TempDir()
	os.WriteFile(filepath.Join(dir, "OLDONE.zip"), zipLike(5000, 1), 0o600)
	r := start(t, Options{Diag: DiagOptions{Dir: dir, MaxTotal: 4000}})
	if code, _ := r.post(t, "/diag", zipLike(500, 2)); code != http.StatusInsufficientStorage {
		t.Errorf("full folder: %d", code)
	}
	off := start(t, Options{})
	if code, _ := off.post(t, "/diag", zipLike(500, 2)); code != 404 {
		t.Errorf("off: %d", code)
	}
}
