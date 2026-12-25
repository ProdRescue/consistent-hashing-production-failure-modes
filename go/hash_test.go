package chlab

import "testing"

func TestLookupDeterministicAndInRange(t *testing.T) {
	nodes := MakeNodes(64)
	keys := MakeKeys(2000)
	ring := NewRingRouter(nodes, 160)
	hrw := NewHRWRouter(nodes)
	maglev := NewMaglevRouter(nodes, 65537)

	for _, k := range keys {
		r1 := ring.Lookup(k)
		if r1 != ring.Lookup(k) || int(r1) >= len(nodes) {
			t.Fatalf("ring lookup unstable or out of range: %d", r1)
		}
		h1 := hrw.Lookup(k)
		if h1 != hrw.Lookup(k) || int(h1) >= len(nodes) {
			t.Fatalf("hrw lookup unstable or out of range: %d", h1)
		}
		m1 := maglev.Lookup(k)
		if m1 != maglev.Lookup(k) || int(m1) >= len(nodes) {
			t.Fatalf("maglev lookup unstable or out of range: %d", m1)
		}
		j1 := JumpConsistentHash(k, len(nodes))
		if j1 != JumpConsistentHash(k, len(nodes)) || int(j1) >= len(nodes) {
			t.Fatalf("jump lookup unstable or out of range: %d", j1)
		}
	}
}

func TestMaglevTableIsComplete(t *testing.T) {
	nodes := MakeNodes(64)
	maglev := NewMaglevRouter(nodes, 65537)
	if len(maglev.table) != 65537 {
		t.Fatalf("table size = %d, want 65537", len(maglev.table))
	}
	seen := make([]int, len(nodes))
	for _, v := range maglev.table {
		if int(v) >= len(nodes) {
			t.Fatalf("table entry %d out of range", v)
		}
		seen[v]++
	}
	for i, c := range seen {
		if c == 0 {
			t.Fatalf("backend %d missing from maglev table", i)
		}
	}
}

func TestJumpHashTailRemovalMovesAboutOneOverN(t *testing.T) {
	keys := MakeKeys(100000)
	moved := 0
	for _, k := range keys {
		if JumpConsistentHash(k, 64) != JumpConsistentHash(k, 63) {
			moved++
		}
	}
	pct := float64(moved) / float64(len(keys)) * 100
	// Removing the last bucket should move close to 1/64 = 1.5625%.
	if pct < 1.2 || pct > 2.0 {
		t.Fatalf("tail removal moved %.3f%%, expected near 1.5625%%", pct)
	}
}

func TestSingleThreadedBoundedRespectsCapWhenCallerIncrements(t *testing.T) {
	nodes := MakeNodes(8)
	ring := NewRingRouter(nodes, 160)
	loads := make([]int, len(nodes))
	cap := 5
	assigned := 0
	for i := 0; i < len(nodes)*cap; i++ {
		owner := ring.LookupBounded(MakeKeys(1)[0]+uint64(i), loads, cap)
		if loads[owner] >= cap {
			t.Fatalf("selected full backend %d", owner)
		}
		loads[owner]++
		assigned++
	}
	if assigned != len(nodes)*cap {
		t.Fatalf("assigned %d", assigned)
	}
	for i, load := range loads {
		if load > cap {
			t.Fatalf("backend %d load %d exceeds cap %d", i, load, cap)
		}
	}
}
