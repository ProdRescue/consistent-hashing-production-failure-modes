package chlab

import (
	"fmt"
	"sort"
)

// ringEntry is one virtual node on the Ketama-style ring.
// The hash is 8 bytes and the node index is 2 bytes. Go may pad the struct.
// Packed memory math in the article is theoretical and separate from this layout.
type ringEntry struct {
	hash  uint64
	index uint16
}

// RingRouter is a Ketama-style consistent hash ring with virtual nodes.
type RingRouter struct {
	nodes   []string
	entries []ringEntry
}

// NewRingRouter builds a sorted ring with vnodes virtual nodes per backend.
func NewRingRouter(nodes []string, vnodes int) *RingRouter {
	entries := make([]ringEntry, 0, len(nodes)*vnodes)
	for i, n := range nodes {
		for v := 0; v < vnodes; v++ {
			h := hash64([]byte(fmt.Sprintf("%s#v%d", n, v)))
			entries = append(entries, ringEntry{hash: h, index: uint16(i)})
		}
	}
	sort.Slice(entries, func(i, j int) bool { return entries[i].hash < entries[j].hash })
	return &RingRouter{nodes: nodes, entries: entries}
}

// Lookup returns the clockwise owner of keyHash.
func (r *RingRouter) Lookup(keyHash uint64) uint16 {
	idx := sort.Search(len(r.entries), func(i int) bool { return r.entries[i].hash >= keyHash })
	if idx == len(r.entries) {
		idx = 0
	}
	return r.entries[idx].index
}

// LookupBounded is the single-threaded bounded-load reference.
//
// It walks clockwise and returns the first owner whose recorded load is below cap.
// It does not increment loads. The caller must reserve capacity after the call.
//
// This check is not safe for concurrent callers. Two goroutines can both observe
// loads[owner] < cap and both select the same backend, exceeding the bound.
// Use AtomicBoundedRing when more than one goroutine assigns requests.
func (r *RingRouter) LookupBounded(keyHash uint64, loads []int, cap int) uint16 {
	nRing := len(r.entries)
	idx := sort.Search(nRing, func(i int) bool { return r.entries[i].hash >= keyHash })
	if idx == nRing {
		idx = 0
	}
	for step := 0; step < nRing; step++ {
		owner := r.entries[(idx+step)%nRing].index
		if loads[owner] < cap {
			return owner
		}
	}
	return r.entries[idx].index
}

// startIndex returns the ring position of the clockwise owner.
func (r *RingRouter) startIndex(keyHash uint64) int {
	idx := sort.Search(len(r.entries), func(i int) bool { return r.entries[i].hash >= keyHash })
	if idx == len(r.entries) {
		idx = 0
	}
	return idx
}

// NodeCount returns the number of backends.
func (r *RingRouter) NodeCount() int { return len(r.nodes) }
