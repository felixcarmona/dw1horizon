package referee

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
)

// The referee's data package: what a build's tools/online/make_kits.py writes and `online-server -referee-dir` reads.
// The server gets nothing but TMatchStart's arena bytes (screen, half sizes, two fighter records); the fight's start
// state behind them (the screen's map, both species' models, animations and techniques, as the game has them in RAM
// at tick 0) is the player's disc's data run through the game, which neither the repository nor the server may carry
// or compose. So the build makes one kit per proven arena from its own disc (two clients and the referee agreeing on
// a whole fight), and the package travels as a unit: manifest.json lists the module and every kit with its SHA-256,
// the server checks all of it before it opens (VerifyPackage) and installs a new one only whole (InstallPackage).
// A room asking for an arena the package does not hold is refused when its match starts, before any tick.

// ManifestName is the package's table of contents.
const ManifestName = "manifest.json"

// PackageFormat is the manifest's format; a server refuses another.
const PackageFormat = "dw1horizon-referee-package/1"

// Manifest is manifest.json.
type Manifest struct {
	Format string `json:"format"`
	// Stamp: the battle stamp of the game build the package was made from (the module's, and every kit's)
	Stamp  uint32       `json:"stamp"`
	Module PackageFile  `json:"module"`
	Kits   []PackageKit `json:"kits"`
}

// PackageFile is one file of the package and its SHA-256 (hex).
type PackageFile struct {
	File   string `json:"file"`
	SHA256 string `json:"sha256"`
}

// PackageKit is one proven arena: its kit file (kit-KEY.img, KEY = KitKey of the arena bytes) and what it is.
type PackageKit struct {
	PackageFile
	Key     string `json:"key"`
	Screen  int    `json:"screen"`
	Species int    `json:"species"`
	Wild    int    `json:"wild"`
}

var kitName = regexp.MustCompile(`^kit-([0-9a-f]{8})\.img$`)

// ReadManifest reads DIR/manifest.json.
func ReadManifest(dir string) (*Manifest, error) {
	b, err := os.ReadFile(filepath.Join(dir, ManifestName))
	if err != nil {
		return nil, err
	}
	var m Manifest
	if err := json.Unmarshal(b, &m); err != nil {
		return nil, fmt.Errorf("%s: %v", ManifestName, err)
	}
	if m.Format != PackageFormat {
		return nil, fmt.Errorf("%s: format %q, this server reads %q", ManifestName, m.Format, PackageFormat)
	}
	return &m, nil
}

func fileSum(path string) ([]byte, string, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, "", err
	}
	s := sha256.Sum256(b)
	return b, hex.EncodeToString(s[:]), nil
}

// VerifyPackage checks the package in dir against its manifest and the battle stamp the module reports (stamp is
// called with the module's bytes once its checksum holds): the module and every kit present with the listed
// SHA-256, each kit named after its key and stamped for this module (KitCheck), and no kit in the folder that the
// manifest does not list. It returns the manifest and the module's bytes.
func VerifyPackage(dir string, stamp func(wasm []byte) (uint32, error)) (*Manifest, []byte, error) {
	m, err := ReadManifest(dir)
	if err != nil {
		return nil, nil, err
	}
	if m.Module.File != "b2p.wasm" {
		return nil, nil, fmt.Errorf("module %q: the server loads b2p.wasm", m.Module.File)
	}
	wasm, sum, err := fileSum(filepath.Join(dir, m.Module.File))
	if err != nil {
		return nil, nil, fmt.Errorf("module: %v", err)
	}
	if sum != m.Module.SHA256 {
		return nil, nil, fmt.Errorf("module %s: SHA-256 %s, the manifest lists %s", m.Module.File, sum[:12], short(m.Module.SHA256))
	}
	got, err := stamp(wasm)
	if err != nil {
		return nil, nil, fmt.Errorf("module %s: %v", m.Module.File, err)
	}
	if got != m.Stamp {
		return nil, nil, fmt.Errorf("module %s has battle stamp %d, the manifest %d", m.Module.File, got, m.Stamp)
	}
	listed := map[string]bool{}
	for _, k := range m.Kits {
		n := kitName.FindStringSubmatch(k.File)
		if n == nil || n[1] != k.Key || filepath.Base(k.File) != k.File {
			return nil, nil, fmt.Errorf("kit %q: not named kit-KEY.img after its key %q", k.File, k.Key)
		}
		if listed[k.File] {
			return nil, nil, fmt.Errorf("kit %s listed twice", k.File)
		}
		listed[k.File] = true
		b, sum, err := fileSum(filepath.Join(dir, k.File))
		if err != nil {
			return nil, nil, fmt.Errorf("kit %s: %v", k.File, err)
		}
		if sum != k.SHA256 {
			return nil, nil, fmt.Errorf("kit %s: SHA-256 %s, the manifest lists %s", k.File, sum[:12], short(k.SHA256))
		}
		if err := KitCheck(b, m.Stamp, wasm); err != nil {
			return nil, nil, fmt.Errorf("kit %s: %v", k.File, err)
		}
	}
	extra, _ := filepath.Glob(filepath.Join(dir, "kit-*.img"))
	for _, e := range extra {
		if !listed[filepath.Base(e)] {
			return nil, nil, fmt.Errorf("kit %s is not in the manifest (left from another package?)", filepath.Base(e))
		}
	}
	return m, wasm, nil
}

func short(s string) string {
	if len(s) > 12 {
		return s[:12]
	}
	return s
}

// Has says whether the package holds a kit for these arena bytes.
func (m *Manifest) Has(arena []byte) bool {
	key := fmt.Sprintf("%08x", KitKey(arena))
	for _, k := range m.Kits {
		if k.Key == key {
			return true
		}
	}
	return false
}

// HasScreen says whether the package holds a kit on this screen (a room's map, TCreateRoom).
func (m *Manifest) HasScreen(screen int) bool {
	for _, k := range m.Kits {
		if k.Screen == screen {
			return true
		}
	}
	return false
}

// InstallPackage verifies the package in src and puts it in dst whole: copied into a new folder beside dst, checked
// again there, then swapped in with renames (the previous one stays as dst.previous). A running server keeps the
// files it loaded; restart it to referee with the new package.
func InstallPackage(src, dst string, stamp func(wasm []byte) (uint32, error)) (*Manifest, error) {
	m, _, err := VerifyPackage(src, stamp)
	if err != nil {
		return nil, fmt.Errorf("%s: %v", src, err)
	}
	dst = filepath.Clean(dst)
	tmp := dst + ".installing"
	if err := os.RemoveAll(tmp); err != nil {
		return nil, err
	}
	if err := os.MkdirAll(tmp, 0o755); err != nil {
		return nil, err
	}
	files := []string{ManifestName, m.Module.File}
	for _, k := range m.Kits {
		files = append(files, k.File)
	}
	sort.Strings(files)
	for _, f := range files {
		b, err := os.ReadFile(filepath.Join(src, f))
		if err == nil {
			err = writeSynced(filepath.Join(tmp, f), b)
		}
		if err != nil {
			os.RemoveAll(tmp)
			return nil, err
		}
	}
	if _, _, err := VerifyPackage(tmp, stamp); err != nil {
		os.RemoveAll(tmp)
		return nil, fmt.Errorf("the copy: %v", err)
	}
	prev := dst + ".previous"
	if _, err := os.Stat(dst); err == nil {
		if err := os.RemoveAll(prev); err != nil {
			return nil, err
		}
		if err := os.Rename(dst, prev); err != nil {
			return nil, err
		}
	}
	if err := os.Rename(tmp, dst); err != nil {
		return nil, err
	}
	return m, nil
}

func writeSynced(path string, b []byte) error {
	f, err := os.Create(path)
	if err != nil {
		return err
	}
	if _, err := f.Write(b); err != nil {
		f.Close()
		return err
	}
	if err := f.Sync(); err != nil {
		f.Close()
		return err
	}
	return f.Close()
}
