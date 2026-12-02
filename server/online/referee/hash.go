package referee

// The canonical combat-state hash (docs/handoff/online-battles-plan.md, "The canonical combat state"): every client
// writes the same image of its fight after each tick and sends THash(tick, StateHash(image)); the server compares
// them, and the referee hashes its own image of the same tick the same way.
//
// The image, all little-endian, as the game writes it (src/btl/battle_main.c, BTL_onlineHash):
//
//	CombatData       1668 bytes      the whole struct, the four HP-bar screen positions (PlayerDataSub.pos) zeroed
//	for fighter 0, then fighter 1:
//	  Stats            32 bytes      vabId (+28) zeroed
//	  location         16 bytes      VECTOR x, y, z, pad
//	  rotation          8 bytes      SVECTOR x, y, z, then 2 zero bytes
//	  animFrame         2 bytes
//	  frameCount        2 bytes
//	BATTLE_FRAME_COUNT  4 bytes
//	session rng         4 bytes      the match's logic stream (not the drawing one)
//	tick                4 bytes
//
// 1800 bytes in all (1668 + 2 x 60 + 12).

const (
	fnvBasis = 0x811C9DC5
	fnvPrime = 0x01000193
)

// StateHash is FNV-1a (32 bits) over a canonical combat-state image.
func StateHash(image []byte) uint32 {
	h := uint32(fnvBasis)
	for _, b := range image {
		h ^= uint32(b)
		h *= fnvPrime
	}
	return h
}
