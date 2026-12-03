package referee

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// a package as make_kits.py writes it, with a stand-in module whose battle stamp is 7
func testPackage(t *testing.T, arena []byte) (string, func([]byte) (uint32, error)) {
	t.Helper()
	dir := t.TempDir()
	wasm := []byte("module one")
	sum := func(b []byte) string { s := sha256.Sum256(b); return hex.EncodeToString(s[:]) }
	kit := append(make([]byte, 2*4100), KitStamp(7, wasm)...)
	key := fmt.Sprintf("%08x", KitKey(arena))
	m := Manifest{Format: PackageFormat, Stamp: 7, Module: PackageFile{"b2p.wasm", sum(wasm)},
		Kits: []PackageKit{{PackageFile{"kit-" + key + ".img", sum(kit)}, key, 116, 3, 0x25}}}
	mj, _ := json.Marshal(m)
	for name, b := range map[string][]byte{"b2p.wasm": wasm, "kit-" + key + ".img": kit, ManifestName: mj} {
		if err := os.WriteFile(filepath.Join(dir, name), b, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	return dir, func(w []byte) (uint32, error) {
		if string(w) == "module one" {
			return 7, nil
		}
		return 9, nil
	}
}

func testArena() []byte {
	a := make([]byte, arenaLen)
	a[1] = 116
	a[6+1] = 3
	return a
}

func TestPackageVerifies(t *testing.T) {
	arena := testArena()
	dir, stamp := testPackage(t, arena)
	m, wasm, err := VerifyPackage(dir, stamp)
	if err != nil {
		t.Fatalf("a whole package refused: %v", err)
	}
	if string(wasm) != "module one" || !m.Has(arena) {
		t.Fatalf("module %q, has the arena %v", wasm, m.Has(arena))
	}
	other := testArena()
	other[1] = 117
	if m.Has(other) {
		t.Fatal("an arena the package does not hold is offered")
	}
}

func TestPackageRefused(t *testing.T) {
	arena := testArena()
	key := fmt.Sprintf("kit-%08x.img", KitKey(arena))
	for _, c := range []struct {
		name  string
		spoil func(dir string)
		want  string
	}{
		{"tampered kit", func(d string) { appendTo(d, key, []byte{0}) }, "SHA-256"},
		{"missing kit", func(d string) { os.Remove(filepath.Join(d, key)) }, "no such file"},
		{"tampered module", func(d string) { appendTo(d, "b2p.wasm", []byte{0}) }, "module b2p.wasm: SHA-256"},
		{"unlisted kit", func(d string) { os.WriteFile(filepath.Join(d, "kit-00000001.img"), nil, 0o644) }, "not in the manifest"},
		{"another build", func(d string) { editManifest(d, func(m *Manifest) { m.Stamp = 8 }) }, "battle stamp 7, the manifest 8"},
		{"another format", func(d string) { editManifest(d, func(m *Manifest) { m.Format = "x/2" }) }, "format"},
		{"misnamed kit", func(d string) { editManifest(d, func(m *Manifest) { m.Kits[0].Key = "00000002" }) }, "not named"},
		{"no manifest", func(d string) { os.Remove(filepath.Join(d, ManifestName)) }, "no such file"},
	} {
		dir, stamp := testPackage(t, arena)
		c.spoil(dir)
		_, _, err := VerifyPackage(dir, stamp)
		if err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%s: got %v, want %q", c.name, err, c.want)
		}
	}
	// a stale kit: stamped for another module, listed with its right checksum
	dir, stamp := testPackage(t, arena)
	stale := append(make([]byte, 2*4100), KitStamp(7, []byte("module zero"))...)
	os.WriteFile(filepath.Join(dir, key), stale, 0o644)
	editManifest(dir, func(m *Manifest) { s := sha256.Sum256(stale); m.Kits[0].SHA256 = hex.EncodeToString(s[:]) })
	if _, _, err := VerifyPackage(dir, stamp); err == nil || !strings.Contains(err.Error(), "made for combat module") {
		t.Errorf("stale kit: got %v", err)
	}
}

func TestInstallPackage(t *testing.T) {
	arena := testArena()
	src, stamp := testPackage(t, arena)
	dst := filepath.Join(t.TempDir(), "referee")
	if _, err := InstallPackage(src, dst, stamp); err != nil {
		t.Fatal(err)
	}
	if _, _, err := VerifyPackage(dst, stamp); err != nil {
		t.Fatalf("installed package: %v", err)
	}
	// a broken package changes nothing; a good one replaces the installed one and keeps it as .previous
	bad, _ := testPackage(t, arena)
	appendTo(bad, "b2p.wasm", []byte{1})
	if _, err := InstallPackage(bad, dst, stamp); err == nil {
		t.Fatal("a broken package installed")
	}
	if _, _, err := VerifyPackage(dst, stamp); err != nil {
		t.Fatalf("after a refused install: %v", err)
	}
	if _, err := os.Stat(dst + ".installing"); err == nil {
		t.Fatal("the refused copy was left behind")
	}
	if _, err := InstallPackage(src, dst, stamp); err != nil {
		t.Fatal(err)
	}
	if _, _, err := VerifyPackage(dst+".previous", stamp); err != nil {
		t.Fatalf("previous package: %v", err)
	}
}

func appendTo(dir, name string, b []byte) {
	p := filepath.Join(dir, name)
	old, _ := os.ReadFile(p)
	os.WriteFile(p, append(old, b...), 0o644)
}

func editManifest(dir string, f func(*Manifest)) {
	p := filepath.Join(dir, ManifestName)
	var m Manifest
	b, _ := os.ReadFile(p)
	json.Unmarshal(b, &m)
	f(&m)
	b, _ = json.Marshal(m)
	os.WriteFile(p, b, 0o644)
}
