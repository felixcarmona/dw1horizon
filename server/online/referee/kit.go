package referee

import (
	"bytes"
	"crypto/sha1"
	"encoding/binary"
	"encoding/hex"
	"fmt"
)

// A start state (kit-KEY.img, arena-HASH.img) ends with a stamp of what it was made for, after its 4100-byte page
// records (shorter than one record, so Load's page loop never reads it): "DWKIT1\x00\x00", the battle stamp of the
// game build it was taken from (u32, little-endian) and the SHA-1 of the combat module (b2p.wasm) its pointers were
// moved for. tools/online/make_kits.py writes it. A state from another build would set up a fight that is not the
// games' (or trap), so the server refuses it.
var kitMagic = []byte("DWKIT1\x00\x00")

const kitStampLen = 8 + 4 + 20

// KitStamp is the stamp make_kits.py appends to a start state.
func KitStamp(stamp uint32, wasm []byte) []byte {
	b := append([]byte(nil), kitMagic...)
	b = binary.LittleEndian.AppendUint32(b, stamp)
	s := sha1.Sum(wasm)
	return append(b, s[:]...)
}

// KitCheck says why a start state cannot be used with this module (nil: it can): no stamp (made before stamps), or
// another battle stamp or module.
func KitCheck(img []byte, stamp uint32, wasm []byte) error {
	n := len(img) % 4100
	if n != kitStampLen || !bytes.Equal(img[len(img)-n:len(img)-n+8], kitMagic) {
		return fmt.Errorf("no kit stamp (made before kit stamps, or not by make_kits.py): remake it with tools/online/make_kits.py from this build")
	}
	t := img[len(img)-n:]
	ks := binary.LittleEndian.Uint32(t[8:])
	sum := sha1.Sum(wasm)
	if ks != stamp {
		return fmt.Errorf("made for battle stamp %d, the module has %d: a kit of another game build; remake it with tools/online/make_kits.py from this build", ks, stamp)
	}
	if !bytes.Equal(t[12:32], sum[:]) {
		return fmt.Errorf("made for combat module %s, b2p.wasm is %s: remake it with tools/online/make_kits.py from this build",
			hex.EncodeToString(t[12:32])[:12], hex.EncodeToString(sum[:])[:12])
	}
	return nil
}
