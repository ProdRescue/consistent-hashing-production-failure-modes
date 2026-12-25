package chlab

// MaglevRouter is Maglev consistent hashing (Eisenbud et al., Google NSDI 2016).
type MaglevRouter struct {
	table []uint16
	m     uint64
}

// NewMaglevRouter builds a lookup table of tableSize entries.
// tableSize should be prime. The published benchmarks use 65537.
func NewMaglevRouter(nodes []string, tableSize int) *MaglevRouter {
	n := len(nodes)
	m := tableSize
	offsets := make([]int, n)
	skips := make([]int, n)
	for i, node := range nodes {
		h1, h2 := hash64Pair([]byte(node))
		offsets[i] = int(h1 % uint64(m))
		skips[i] = int(h2%uint64(m-1)) + 1
	}
	next := make([]int, n)
	entry := make([]int, m)
	for i := range entry {
		entry[i] = -1
	}
	filled := 0
	for filled < m {
		for i := 0; i < n; i++ {
			c := (offsets[i] + next[i]*skips[i]) % m
			for entry[c] >= 0 {
				next[i]++
				c = (offsets[i] + next[i]*skips[i]) % m
			}
			entry[c] = i
			next[i]++
			filled++
			if filled == m {
				break
			}
		}
	}
	table := make([]uint16, m)
	for i, v := range entry {
		table[i] = uint16(v)
	}
	return &MaglevRouter{table: table, m: uint64(m)}
}

// Lookup is an O(1) table lookup.
func (r *MaglevRouter) Lookup(keyHash uint64) uint16 {
	return r.table[keyHash%r.m]
}
