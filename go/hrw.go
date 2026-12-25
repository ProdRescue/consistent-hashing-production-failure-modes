package chlab

// HRWRouter is rendezvous hashing (highest random weight).
type HRWRouter struct {
	nodeHashes []uint64
}

// NewHRWRouter precomputes one hash per backend.
func NewHRWRouter(nodes []string) *HRWRouter {
	nh := make([]uint64, len(nodes))
	for i, n := range nodes {
		nh[i] = hash64([]byte(n))
	}
	return &HRWRouter{nodeHashes: nh}
}

func mix64(x uint64) uint64 {
	x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9
	x = (x ^ (x >> 27)) * 0x94d049bb133111eb
	return x ^ (x >> 31)
}

// Lookup returns the backend with the highest mixed score for keyHash.
func (r *HRWRouter) Lookup(keyHash uint64) uint16 {
	var best uint16
	var bestScore uint64
	for i, nh := range r.nodeHashes {
		s := mix64(keyHash ^ nh)
		if i == 0 || s > bestScore {
			bestScore = s
			best = uint16(i)
		}
	}
	return best
}
