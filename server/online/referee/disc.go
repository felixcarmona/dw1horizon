package referee

import (
	"encoding/binary"
	"fmt"
	"sort"
)

// Disc is the part of the builder's game disc the referee reads while it dresses a fight in the match's partners
// (online_dress.c): the files of the Digimon models, their textures and the techniques' effects, as 2048-byte sectors
// at their places on the disc. It is the package's disc.sectors (tools/online/make_kits.py makes it from the build's
// own disc; neither the repository nor the server holds any of it otherwise):
//
//	"HZSECT01", extent count n (u32 LE), n extents (first sector u32 LE, sectors u32 LE), then every extent's sectors
//	in that order.
//
// A read outside every extent gives zeros and is counted (Misses): the fight it was for cannot be the games'.
type Disc struct {
	ext  []discExtent
	data []byte
	raw  bool // data is a whole disc image of 2352-byte sectors (DiscImage)
}

type discExtent struct {
	lba, n, off uint32
}

const discMagic = "HZSECT01"

// ParseDisc reads disc.sectors.
func ParseDisc(b []byte) (*Disc, error) {
	if len(b) < 12 || string(b[:8]) != discMagic {
		return nil, fmt.Errorf("disc sectors: not %s", discMagic)
	}
	n := binary.LittleEndian.Uint32(b[8:])
	head := 12 + 8*uint64(n)
	if uint64(len(b)) < head {
		return nil, fmt.Errorf("disc sectors: %d extents do not fit", n)
	}
	d := &Disc{data: b[head:]}
	off := uint64(0)
	for i := uint32(0); i < n; i++ {
		e := discExtent{lba: binary.LittleEndian.Uint32(b[12+8*i:]), n: binary.LittleEndian.Uint32(b[16+8*i:]), off: uint32(off)}
		off += uint64(e.n) * 2048
		d.ext = append(d.ext, e)
	}
	if off != uint64(len(d.data)) {
		return nil, fmt.Errorf("disc sectors: extents hold %d bytes, the file %d", off, len(d.data))
	}
	if !sort.SliceIsSorted(d.ext, func(i, j int) bool { return d.ext[i].lba < d.ext[j].lba }) {
		return nil, fmt.Errorf("disc sectors: extents out of order")
	}
	for i := 1; i < len(d.ext); i++ {
		if d.ext[i-1].lba+d.ext[i-1].n > d.ext[i].lba {
			return nil, fmt.Errorf("disc sectors: extents overlap at sector %d", d.ext[i].lba)
		}
	}
	return d, nil
}

// DiscImage is a whole disc image (a .bin of 2352-byte mode 2 sectors) read as disc sectors: make_kits.py's survey of
// what a package must hold, never a server's.
func DiscImage(bin []byte) *Disc { return &Disc{data: bin, raw: true} }

// Sector is the 2048 bytes of sector lba, or nil when the package does not hold it.
func (d *Disc) Sector(lba uint32) []byte {
	if d == nil {
		return nil
	}
	if d.raw {
		o := uint64(lba)*2352 + 24
		if o+2048 > uint64(len(d.data)) {
			return nil
		}
		return d.data[o : o+2048]
	}
	i := sort.Search(len(d.ext), func(i int) bool { return d.ext[i].lba+d.ext[i].n > lba })
	if i == len(d.ext) || d.ext[i].lba > lba {
		return nil
	}
	o := d.ext[i].off + (lba-d.ext[i].lba)*2048
	return d.data[o : o+2048]
}

// Size is the bytes of sectors held.
func (d *Disc) Size() int { return len(d.data) }
