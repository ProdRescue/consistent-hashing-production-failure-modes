package chlab

import "sync/atomic"

// AtomicBoundedRing reserves bounded-load capacity with compare-and-swap.
//
// The single-threaded reference checks loads[owner] < cap and lets the caller
// increment later. Under concurrency that is a check-then-act race: several
// goroutines can pass the check before any of them increments, so a backend
// can exceed cap.
//
// Reserve closes that window. For each candidate owner it loads the current
// count, rejects the owner when the count is already at cap, and otherwise
// tries to CAS the count from cur to cur+1. A failed CAS retries the same
// owner against the updated count. A successful CAS is the reservation.
type AtomicBoundedRing struct {
	ring  *RingRouter
	loads []atomic.Int64
}

// NewAtomicBoundedRing wraps an existing ring with one atomic counter per backend.
func NewAtomicBoundedRing(ring *RingRouter) *AtomicBoundedRing {
	return &AtomicBoundedRing{
		ring:  ring,
		loads: make([]atomic.Int64, ring.NodeCount()),
	}
}

// Reserve assigns keyHash to a backend and atomically claims one unit of capacity.
// ok is false when every backend is already at cap. In that case no counter changes.
func (b *AtomicBoundedRing) Reserve(keyHash uint64, cap int64) (owner uint16, ok bool) {
	nRing := len(b.ring.entries)
	if nRing == 0 || cap <= 0 {
		return 0, false
	}
	idx := b.ring.startIndex(keyHash)
	for step := 0; step < nRing; step++ {
		candidate := b.ring.entries[(idx+step)%nRing].index
		for {
			cur := b.loads[candidate].Load()
			if cur >= cap {
				break
			}
			if b.loads[candidate].CompareAndSwap(cur, cur+1) {
				return candidate, true
			}
		}
	}
	return 0, false
}

// Release returns one reserved unit to owner. It never drops below zero.
func (b *AtomicBoundedRing) Release(owner uint16) {
	for {
		cur := b.loads[owner].Load()
		if cur <= 0 {
			return
		}
		if b.loads[owner].CompareAndSwap(cur, cur-1) {
			return
		}
	}
}

// Load returns the reserved count for owner.
func (b *AtomicBoundedRing) Load(owner uint16) int64 {
	return b.loads[owner].Load()
}

// Reset clears every reservation. Callers must ensure no Reserve is in flight.
func (b *AtomicBoundedRing) Reset() {
	for i := range b.loads {
		b.loads[i].Store(0)
	}
}
