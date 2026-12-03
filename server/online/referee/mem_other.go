//go:build !linux

package referee

import "github.com/tetratelabs/wazero/experimental"

// elsewhere: wazero's own allocator (see mem_linux.go for why Linux has its own)
var memAlloc experimental.MemoryAllocator
