//go:build linux

package referee

import (
	"syscall"

	"github.com/tetratelabs/wazero/experimental"
)

// The combat module declares a 2080 MB memory (the game's addresses are used as they are, from 0x80000000) and a
// fight touches about 2.5 MB of it. With wazero's own allocator every fight's memory is a Go slice that is zeroed in
// full when its span is reused, so each running fight held about 2 GB of resident memory (measured: 10 fights, 21 GB).
// Here each fight's memory is its own anonymous mapping, reserved but not committed: only the pages written take
// memory, and closing the fight returns them to the system.
type mmapMem struct{ b []byte }

func (m *mmapMem) Reallocate(size uint64) []byte {
	if size > uint64(len(m.b)) {
		return nil
	}
	return m.b[:size]
}

func (m *mmapMem) Free() {
	if m.b != nil {
		syscall.Munmap(m.b)
		m.b = nil
	}
}

var memAlloc experimental.MemoryAllocator = experimental.MemoryAllocatorFunc(func(cap, max uint64) experimental.LinearMemory {
	if max < cap {
		max = cap
	}
	b, err := syscall.Mmap(-1, 0, int(max), syscall.PROT_READ|syscall.PROT_WRITE, syscall.MAP_PRIVATE|syscall.MAP_ANON|syscall.MAP_NORESERVE)
	if err != nil {
		return &mmapMem{}
	}
	return &mmapMem{b: b}
})
