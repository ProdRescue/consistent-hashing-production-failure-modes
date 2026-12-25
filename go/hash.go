package chlab

import (
	"crypto/sha256"
	"encoding/binary"
	"fmt"
)

func hash64(data []byte) uint64 {
	sum := sha256.Sum256(data)
	return binary.LittleEndian.Uint64(sum[:8])
}

func hash64Pair(data []byte) (uint64, uint64) {
	sum := sha256.Sum256(data)
	return binary.LittleEndian.Uint64(sum[:8]), binary.LittleEndian.Uint64(sum[8:16])
}

// FNV1a64 is a fast non-cryptographic hash used on the lookup hot path.
// The published lookup benchmarks hash keys with this function before routing.
func FNV1a64(s string) uint64 {
	var h uint64 = 14695981039346656037
	for i := 0; i < len(s); i++ {
		h ^= uint64(s[i])
		h *= 1099511628211
	}
	return h
}

// MakeNodes returns stable backend names used by the published benchmarks.
func MakeNodes(n int) []string {
	nodes := make([]string, n)
	for i := 0; i < n; i++ {
		nodes[i] = fmt.Sprintf("node-%04d.prod.internal", i)
	}
	return nodes
}

// MakeKeys returns precomputed FNV-1a hashes for video_chunk keys.
func MakeKeys(count int) []uint64 {
	keys := make([]uint64, count)
	for i := 0; i < count; i++ {
		keys[i] = FNV1a64(fmt.Sprintf("video_chunk:%d", i))
	}
	return keys
}
