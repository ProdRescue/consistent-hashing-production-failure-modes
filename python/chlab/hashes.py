"""Hashing algorithms used by the ProdRescue consistent hashing lab.

Implementations are copied from the simulation that produced the published
Medium results. Hash function: BLAKE2b truncated to 64 bits.

Bounded-load lookup here is a single-threaded reference. It checks
loads[owner] < cap and returns the owner. The caller increments the load.
That check-then-act sequence is safe only when one thread owns the load map.
Concurrent callers need an atomic reservation. See go/bounded_atomic.go.
"""

import bisect
import hashlib
import struct
def h64(data: bytes) -> int:
    return struct.unpack("<Q", hashlib.blake2b(data, digest_size=8).digest())[0]


def h64_pair(data: bytes) -> tuple[int, int]:
    d = hashlib.blake2b(data, digest_size=16).digest()
    return struct.unpack("<QQ", d)


# ---------------------------------------------------------------------------
# 1. Classic Ring & Virtual Nodes Ring
# ---------------------------------------------------------------------------
class HashRing:
    def __init__(self, nodes: list[str], vnodes: int = 1):
        self.nodes = list(nodes)
        self.vnodes = vnodes
        ring = []
        for node in self.nodes:
            for v in range(vnodes):
                pos = h64(f"{node}#v{v}".encode())
                ring.append((pos, node))
        ring.sort(key=lambda x: x[0])
        self.positions = [p for p, _ in ring]
        self.owners = [n for _, n in ring]

    def lookup(self, key: str) -> str:
        kh = h64(key.encode())
        idx = bisect.bisect_left(self.positions, kh)
        if idx == len(self.positions):
            idx = 0
        return self.owners[idx]

    def lookup_bounded(self, key: str, loads: dict[str, int], cap: int) -> tuple[str, int]:
        """Bounded-Load Consistent Hashing (Mirrokni, Thorup, Zadimoghaddam 2016)."""
        kh = h64(key.encode())
        idx = bisect.bisect_left(self.positions, kh)
        n_ring = len(self.positions)
        if idx == n_ring:
            idx = 0
        seen = set()
        probes = 0
        for step in range(n_ring):
            owner = self.owners[(idx + step) % n_ring]
            if owner in seen:
                continue
            seen.add(owner)
            probes += 1
            if loads[owner] < cap:
                return owner, probes - 1
        # Fallback if all nodes at cap (rounding edge case)
        min_node = min(self.nodes, key=lambda nd: loads[nd])
        return min_node, probes - 1


# ---------------------------------------------------------------------------
# 2. Rendezvous (HRW) Hashing
# ---------------------------------------------------------------------------
class RendezvousHash:
    def __init__(self, nodes: list[str]):
        self.nodes = list(nodes)

    def lookup(self, key: str) -> str:
        best_node = self.nodes[0]
        best_score = -1
        kb = key.encode()
        for node in self.nodes:
            score = h64(kb + b"|" + node.encode())
            if score > best_score:
                best_score = score
                best_node = node
        return best_node


# ---------------------------------------------------------------------------
# 3. Jump Consistent Hash (Lamping & Veach, 2014)
# ---------------------------------------------------------------------------
def jump_consistent_hash(key_u64: int, num_buckets: int) -> int:
    b = -1
    j = 0
    k = key_u64
    while j < num_buckets:
        b = j
        k = ((k * 2862933555777941757) + 1) & 0xFFFFFFFFFFFFFFFF
        j = int((b + 1) * (float(1 << 31) / float((k >> 33) + 1)))
    return b


class JumpHashRouter:
    def __init__(self, nodes: list[str]):
        self.nodes = list(nodes)

    def lookup(self, key: str) -> str:
        idx = jump_consistent_hash(h64(key.encode()), len(self.nodes))
        return self.nodes[idx]


# ---------------------------------------------------------------------------
# 4. Maglev Consistent Hashing (Eisenbud et al., Google NSDI 2016)
# ---------------------------------------------------------------------------
class MaglevHash:
    def __init__(self, nodes: list[str], table_size: int = 65537):
        self.nodes = list(nodes)
        self.M = table_size
        self.table = self._build_table()

    def _build_table(self) -> list[str]:
        N = len(self.nodes)
        M = self.M
        offsets = []
        skips = []
        for node in self.nodes:
            h1, h2 = h64_pair(node.encode())
            offsets.append(h1 % M)
            skips.append((h2 % (M - 1)) + 1)

        next_idx = [0] * N
        entry = [-1] * M
        filled = 0
        while filled < M:
            for i in range(N):
                c = (offsets[i] + next_idx[i] * skips[i]) % M
                while entry[c] >= 0:
                    next_idx[i] += 1
                    c = (offsets[i] + next_idx[i] * skips[i]) % M
                entry[c] = i
                next_idx[i] += 1
                filled += 1
                if filled == M:
                    break
        return [self.nodes[i] for i in entry]

    def lookup(self, key: str) -> str:
        return self.table[h64(key.encode()) % self.M]

