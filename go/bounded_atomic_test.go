package chlab

import (
	"sync"
	"sync/atomic"
	"testing"
)

func TestAtomicBoundedRingNeverExceedsCap(t *testing.T) {
	const (
		nodesN     = 16
		cap        = int64(25)
		goroutines = 32
		perG       = 400
	)
	ring := NewAtomicBoundedRing(NewRingRouter(MakeNodes(nodesN), 160))
	keys := MakeKeys(goroutines * perG)

	var accepted atomic.Int64
	var rejected atomic.Int64
	var wg sync.WaitGroup
	wg.Add(goroutines)
	for g := 0; g < goroutines; g++ {
		go func(g int) {
			defer wg.Done()
			start := g * perG
			for i := 0; i < perG; i++ {
				_, ok := ring.Reserve(keys[start+i], cap)
				if ok {
					accepted.Add(1)
				} else {
					rejected.Add(1)
				}
			}
		}(g)
	}
	wg.Wait()

	var total int64
	for i := 0; i < nodesN; i++ {
		load := ring.Load(uint16(i))
		if load > cap {
			t.Fatalf("backend %d load %d exceeds cap %d", i, load, cap)
		}
		if load < 0 {
			t.Fatalf("backend %d load %d is negative", i, load)
		}
		total += load
	}
	if total != accepted.Load() {
		t.Fatalf("sum of loads %d != accepted reservations %d", total, accepted.Load())
	}
	if accepted.Load()+rejected.Load() != int64(goroutines*perG) {
		t.Fatalf("accepted+rejected = %d, want %d", accepted.Load()+rejected.Load(), goroutines*perG)
	}
	if accepted.Load() != int64(nodesN)*cap {
		t.Fatalf("accepted %d, want cluster capacity %d", accepted.Load(), int64(nodesN)*cap)
	}
}

func TestAtomicReleaseRestoresCapacity(t *testing.T) {
	ring := NewAtomicBoundedRing(NewRingRouter(MakeNodes(4), 50))
	owner, ok := ring.Reserve(42, 1)
	if !ok {
		t.Fatal("first reservation failed")
	}
	if _, ok := ring.Reserve(42, 1); ok {
		// The same key may land elsewhere while other nodes have capacity.
		// Fill the cluster, then the next reservation must fail.
	}
	for i := 0; i < 16; i++ {
		ring.Reserve(uint64(1000+i), 1)
	}
	if _, ok := ring.Reserve(7, 1); ok {
		t.Fatal("reservation succeeded after the cluster was full")
	}
	ring.Release(owner)
	if ring.Load(owner) != 0 {
		t.Fatalf("release left load %d", ring.Load(owner))
	}
}
