package referee

import (
	"strings"
	"testing"
)

func TestKitCheck(t *testing.T) {
	wasm := []byte("module one")
	pages := make([]byte, 3*4100)
	ok := append(append([]byte(nil), pages...), KitStamp(7, wasm)...)
	if err := KitCheck(ok, 7, wasm); err != nil {
		t.Fatalf("a kit of this build refused: %v", err)
	}
	for _, c := range []struct {
		name  string
		img   []byte
		stamp uint32
		wasm  []byte
		want  string
	}{
		{"no stamp", pages, 7, wasm, "no kit stamp"},
		{"another battle stamp", ok, 8, wasm, "battle stamp 7, the module has 8"},
		{"another module", ok, 7, []byte("module two"), "made for combat module"},
		{"cut short", ok[:len(ok)-1], 7, wasm, "no kit stamp"},
	} {
		err := KitCheck(c.img, c.stamp, c.wasm)
		if err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%s: got %v, want %q", c.name, err, c.want)
		}
	}
}
