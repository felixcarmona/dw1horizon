package referee

import (
	"encoding/binary"
	"os"
	"testing"
)

func TestStateHashIsFNV1a(t *testing.T) {
	for _, c := range []struct {
		in   string
		want uint32
	}{{"", 0x811C9DC5}, {"a", 0xE40C292C}, {"foobar", 0xBF9CF968}} {
		if got := StateHash([]byte(c.in)); got != c.want {
			t.Errorf("StateHash(%q) = %08x, want %08x", c.in, got, c.want)
		}
	}
}

// An image the game wrote in the emulator (DW_STATE_IMAGE: the image's bytes, then the hash it sent as THash, u32
// little-endian): the server's hash must be the game's. Skipped without one.
func TestStateHashMatchesTheGame(t *testing.T) {
	path := os.Getenv("DW_STATE_IMAGE")
	if path == "" {
		t.Skip("DW_STATE_IMAGE not set")
	}
	b, err := os.ReadFile(path)
	if err != nil || len(b) < 8 {
		t.Fatalf("read %s: %v", path, err)
	}
	image, want := b[:len(b)-4], binary.LittleEndian.Uint32(b[len(b)-4:])
	if got := StateHash(image); got != want {
		t.Fatalf("StateHash = %08x, the game sent %08x", got, want)
	}
}
