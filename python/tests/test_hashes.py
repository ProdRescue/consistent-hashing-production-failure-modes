import math
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from chlab.hashes import HashRing, JumpHashRouter, MaglevHash, RendezvousHash, jump_consistent_hash


class HashAlgorithmTests(unittest.TestCase):
    def setUp(self):
        self.nodes = [f"node-{i:03d}" for i in range(64)]
        self.keys = [f"shard_key:{i}" for i in range(2000)]

    def test_lookups_are_deterministic_and_owned(self):
        routers = [
            HashRing(self.nodes, vnodes=160),
            RendezvousHash(self.nodes),
            JumpHashRouter(self.nodes),
            MaglevHash(self.nodes, table_size=65537),
        ]
        for router in routers:
            for key in self.keys:
                owner = router.lookup(key)
                self.assertEqual(owner, router.lookup(key))
                self.assertIn(owner, self.nodes)

    def test_jump_hash_stays_inside_bucket_range(self):
        for buckets in (1, 2, 63, 64, 512):
            for key in range(500):
                bucket = jump_consistent_hash(key, buckets)
                self.assertGreaterEqual(bucket, 0)
                self.assertLess(bucket, buckets)

    def test_bounded_reference_is_single_threaded_check_then_act(self):
        ring = HashRing(self.nodes, vnodes=160)
        loads = {node: 0 for node in self.nodes}
        cap = 3
        for i in range(len(self.nodes) * cap):
            owner, extra = ring.lookup_bounded(f"video_chunk:{i}", loads, cap)
            self.assertLess(loads[owner], cap)
            loads[owner] += 1
            self.assertGreaterEqual(extra, 0)
        self.assertTrue(all(load <= cap for load in loads.values()))
        self.assertEqual(sum(loads.values()), len(self.nodes) * cap)

    def test_capacity_formula_matches_published_regime_c(self):
        # Regime C uses 1280 in-flight requests across 64 nodes.
        inflight = 1280
        n = 64
        expected = {1.05: 21, 1.10: 22, 1.25: 25, 1.50: 30, 2.00: 40}
        for c, cap in expected.items():
            self.assertEqual(math.ceil(c * (inflight / n)), cap)


if __name__ == "__main__":
    unittest.main()
