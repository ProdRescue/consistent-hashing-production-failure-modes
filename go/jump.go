package chlab

// JumpConsistentHash maps key onto buckets [0, numBuckets).
// Buckets are positional. Removing a bucket that is not the last one
// renumbers later buckets, which is why a mid-cluster removal remaps
// far more keys than 1/N. See Lamping and Veach, 2014.
func JumpConsistentHash(key uint64, numBuckets int) uint16 {
	var b int64 = -1
	var j int64 = 0
	for j < int64(numBuckets) {
		b = j
		key = key*2862933555777941757 + 1
		j = int64(float64(b+1) * (float64(int64(1)<<31) / float64((key>>33)+1)))
	}
	return uint16(b)
}
