package chlab

import (
	"fmt"
	"math"
	"testing"
)

var sink uint16

func BenchmarkLookup(b *testing.B) {
	keys := MakeKeys(65536)
	for _, n := range []int{64, 512} {
		nodes := MakeNodes(n)
		ring160 := NewRingRouter(nodes, 160)
		hrw := NewHRWRouter(nodes)
		maglev := NewMaglevRouter(nodes, 65537)
		loads := make([]int, n)
		capVal := int(math.Ceil(1.25 * 20.0))

		b.Run(fmt.Sprintf("Ring160_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				sink = ring160.Lookup(keys[i&65535])
			}
		})
		b.Run(fmt.Sprintf("BoundedRing160_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				sink = ring160.LookupBounded(keys[i&65535], loads, capVal)
			}
		})
		b.Run(fmt.Sprintf("RendezvousHRW_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				sink = hrw.Lookup(keys[i&65535])
			}
		})
		b.Run(fmt.Sprintf("JumpHash_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				sink = JumpConsistentHash(keys[i&65535], n)
			}
		})
		b.Run(fmt.Sprintf("Maglev65537_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				sink = maglev.Lookup(keys[i&65535])
			}
		})
	}
}

func BenchmarkBuild(b *testing.B) {
	for _, n := range []int{64, 512} {
		nodes := MakeNodes(n)
		b.Run(fmt.Sprintf("Build_Ring160_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				_ = NewRingRouter(nodes, 160)
			}
		})
		b.Run(fmt.Sprintf("Build_Maglev65537_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				_ = NewMaglevRouter(nodes, 65537)
			}
		})
	}
}

// BenchmarkAtomicReserve measures the concurrency-safe CAS reservation path.
// It is not part of the published lookup table. Counters are reset whenever a
// reservation fails so the benchmark stays on the reservation path.
func BenchmarkAtomicReserve(b *testing.B) {
	keys := MakeKeys(65536)
	for _, n := range []int{64, 512} {
		nodes := MakeNodes(n)
		ring := NewAtomicBoundedRing(NewRingRouter(nodes, 160))
		capVal := int64(1 << 60)
		b.Run(fmt.Sprintf("AtomicBoundedRing160_N%d", n), func(b *testing.B) {
			for i := 0; i < b.N; i++ {
				owner, ok := ring.Reserve(keys[i&65535], capVal)
				if !ok {
					b.Fatal("reservation failed unexpectedly")
				}
				sink = owner
			}
		})
	}
}
