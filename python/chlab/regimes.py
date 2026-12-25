"""Four simulation regimes from the published consistent hashing experiment.

Seeds, key names, epoch sizes, and rounding are unchanged from simulate.py
so a re-run can be compared with the stored original results.
"""

import csv
import json
import math
import os
from collections import defaultdict

import numpy as np

from .hashes import HashRing, JumpHashRouter, MaglevHash, RendezvousHash
from .metrics import load_stats

def run_all(out_dir: str) -> dict:
    results = {}

    # =========================================================================
    # REGIME A: Uniform Key Distribution (100,000 keys across N = 32, 64, 128)
    # =========================================================================
    print("Running Regime A: Uniform Key Distribution...")
    num_keys = 100_000
    keys = [f"obj:{i}" for i in range(num_keys)]
    regime_a = []

    for N in [32, 64, 128]:
        nodes = [f"node-{i:03d}" for i in range(N)]
        routers = [
            ("Classic Ring (1 vnode)", HashRing(nodes, vnodes=1)),
            ("Ring (50 vnodes)", HashRing(nodes, vnodes=50)),
            ("Ring (160 vnodes / Ketama)", HashRing(nodes, vnodes=160)),
            ("Ring (500 vnodes)", HashRing(nodes, vnodes=500)),
            ("Rendezvous (HRW)", RendezvousHash(nodes)),
            ("Jump Consistent Hash", JumpHashRouter(nodes)),
            ("Maglev (M=65537)", MaglevHash(nodes, table_size=65537)),
        ]
        for name, router in routers:
            counts = defaultdict(int)
            for k in keys:
                counts[router.lookup(k)] += 1
            st = load_stats(counts, nodes)
            st.update({"N": N, "algorithm": name})
            regime_a.append(st)
            print(f"  N={N:3d} | {name:28s} | CV={st['cv_pct']:6.2f}% | Max/Avg={st['max_to_avg']:.3f}x")

    results["regime_a_uniform"] = regime_a

    # =========================================================================
    # REGIME B: Zipfian Hot-Key Request Skew (N = 64, 10,000 keys, 200,000 reqs)
    # Compares stateless algorithms vs Bounded-Load Consistent Hashing (c=1.25)
    # =========================================================================
    print("\nRunning Regime B: Zipfian Hot-Key Skew...")
    N = 64
    nodes = [f"node-{i:03d}" for i in range(N)]
    catalog_size = 10_000
    num_reqs = 256_000
    rng = np.random.default_rng(20261225)

    ring160 = HashRing(nodes, vnodes=160)
    ring500 = HashRing(nodes, vnodes=500)
    maglev = MaglevHash(nodes, table_size=65537)
    jump_r = JumpHashRouter(nodes)
    hrw = RendezvousHash(nodes)

    regime_b = []
    alphas = [0.0, 0.70, 0.99, 1.20]

    for alpha in alphas:
        ranks = np.arange(1, catalog_size + 1, dtype=float)
        if alpha == 0.0:
            probs = np.ones(catalog_size) / catalog_size
        else:
            weights = 1.0 / np.power(ranks, alpha)
            probs = weights / np.sum(weights)

        top1_share = float(probs[0] * 100.0)
        top10_share = float(np.sum(probs[:10]) * 100.0)
        sampled_ids = rng.choice(catalog_size, size=num_reqs, p=probs)
        req_keys = [f"video_chunk:{i}" for i in sampled_ids]

        # Stateless routers
        for name, router in [
            ("Ring (160 vnodes)", ring160),
            ("Ring (500 vnodes)", ring500),
            ("Maglev (M=65537)", maglev),
            ("Jump Consistent Hash", jump_r),
            ("Rendezvous (HRW)", hrw),
        ]:
            counts = defaultdict(int)
            for k in req_keys:
                counts[router.lookup(k)] += 1
            st = load_stats(counts, nodes)
            st.update({
                "alpha": alpha,
                "top1_pct": round(top1_share, 2),
                "top10_pct": round(top10_share, 2),
                "algorithm": name,
                "spillover_pct": 0.0,
                "local_cache_hit_pct": 100.0,
            })
            regime_b.append(st)

        # Bounded-Load Consistent Hashing (c = 1.25) modeled in realistic
        # concurrent request windows (1000 epochs x 200 concurrent requests/epoch)
        # AND cumulative total load tracking
        epoch_size = 200
        num_epochs = num_reqs // epoch_size
        c = 1.25
        cap_epoch = math.ceil(c * (epoch_size / N))
        total_counts = defaultdict(int)
        spills = 0
        # Track per-node LRU/set cache of seen keys (unbounded warm cache after first miss)
        node_caches = {n: set() for n in nodes}
        cache_hits = 0
        for ep in range(num_epochs):
            ep_loads = {n: 0 for n in nodes}
            start = ep * epoch_size
            for k in req_keys[start : start + epoch_size]:
                chosen, extra_probes = ring160.lookup_bounded(k, ep_loads, cap_epoch)
                ep_loads[chosen] += 1
                total_counts[chosen] += 1
                if extra_probes > 0:
                    spills += 1
                if k in node_caches[chosen]:
                    cache_hits += 1
                else:
                    node_caches[chosen].add(k)

        st_bl = load_stats(total_counts, nodes)
        st_bl.update({
            "alpha": alpha,
            "top1_pct": round(top1_share, 2),
            "top10_pct": round(top10_share, 2),
            "algorithm": "Bounded-Load Ring (c=1.25)",
            "spillover_pct": round((spills / num_reqs) * 100.0, 2),
            "local_cache_hit_pct": round((cache_hits / num_reqs) * 100.0, 2),
        })
        regime_b.append(st_bl)
        print(
            f"  alpha={alpha:.2f} (top1={top1_share:5.2f}%) | "
            f"Ring160 Max/Avg={[r for r in regime_b if r['alpha']==alpha and r['algorithm']=='Ring (160 vnodes)'][0]['max_to_avg']:.2f}x | "
            f"Bounded(1.25) Max/Avg={st_bl['max_to_avg']:.2f}x | Spill={st_bl['spillover_pct']:.2f}%"
        )

    results["regime_b_zipf_skew"] = regime_b

    # =========================================================================
    # REGIME C: Bounded-Load Sensitivity Curve (alpha = 0.99, N = 64)
    # Sweep c across [1.05, 1.10, 1.25, 1.50, 2.00, 999 (unbounded)]
    # Measure Max/Avg Load, Spillover %, Mean Extra Probes, and Cold+Warm Cache Hit Rate
    # with a realistic finite per-node cache (256 items/node, LRU-like FIFO)
    # =========================================================================
    print("\nRunning Regime C: Bounded-Load Sensitivity Analysis (alpha = 0.99)...")
    ranks = np.arange(1, catalog_size + 1, dtype=float)
    weights = 1.0 / np.power(ranks, 0.99)
    probs = weights / np.sum(weights)
    sampled_ids = np.random.default_rng(20261226).choice(catalog_size, size=num_reqs, p=probs)
    req_keys_99 = [f"video_chunk:{i}" for i in sampled_ids]

    # Larger concurrent batch (640 in-flight requests across 64 nodes -> avg 10 reqs/node)
    # so c=1.05..2.00 has fine integer granularity (cap = 11, 11, 13, 15, 20)
    inflight = 1280
    epochs_c = num_reqs // inflight
    regime_c = []
    from collections import OrderedDict

    class SimpleLRU:
        def __init__(self, cap: int):
            self.cap = cap
            self.d = OrderedDict()

        def access(self, k: str) -> bool:
            if k in self.d:
                self.d.move_to_end(k)
                return True
            self.d[k] = None
            if len(self.d) > self.cap:
                self.d.popitem(last=False)
            return False

    for c_val in [1.05, 1.10, 1.25, 1.50, 2.00, 100.0]:
        cap = math.ceil(c_val * (inflight / N))
        total_counts = defaultdict(int)
        peak_epoch_max_ratios = []
        spills = 0
        total_probes = 0
        max_probe = 0
        # Per-node finite LRU cache of 128 chunks (total cluster cache = 8,192 chunks vs 10,000 catalog)
        caches = {n: SimpleLRU(128) for n in nodes}
        hits = 0
        for ep in range(epochs_c):
            ep_loads = {n: 0 for n in nodes}
            start = ep * inflight
            for k in req_keys_99[start : start + inflight]:
                chosen, extra_p = ring160.lookup_bounded(k, ep_loads, cap)
                ep_loads[chosen] += 1
                total_counts[chosen] += 1
                if extra_p > 0:
                    spills += 1
                total_probes += extra_p
                if extra_p > max_probe:
                    max_probe = extra_p
                if caches[chosen].access(k):
                    hits += 1
            peak_epoch_max_ratios.append(max(ep_loads.values()) / (inflight / N))

        st = load_stats(total_counts, nodes)
        row = {
            "c": c_val if c_val < 50 else "unbounded",
            "cap_per_node": cap if c_val < 50 else "none",
            "avg_epoch_max_to_avg": round(float(np.mean(peak_epoch_max_ratios)), 3),
            "p99_epoch_max_to_avg": round(float(np.percentile(peak_epoch_max_ratios, 99)), 3),
            "cumulative_max_to_avg": st["max_to_avg"],
            "spillover_pct": round((spills / (epochs_c * inflight)) * 100.0, 2),
            "mean_extra_probes": round(total_probes / (epochs_c * inflight), 4),
            "max_probe_chain": int(max_probe),
            "cache_hit_rate_pct": round((hits / (epochs_c * inflight)) * 100.0, 2),
        }
        regime_c.append(row)
        print(
            f"  c={str(row['c']):9s} | EpochPeak={row['p99_epoch_max_to_avg']:5.2f}x | "
            f"CumMax/Avg={row['cumulative_max_to_avg']:5.2f}x | Spill={row['spillover_pct']:5.2f}% | "
            f"MaxChain={row['max_probe_chain']:2d} | CacheHit={row['cache_hit_rate_pct']:5.2f}%"
        )

    results["regime_c_bounded_sensitivity"] = regime_c

    # =========================================================================
    # REGIME D: Arbitrary Node Failure (Remove node-017 from N = 64 nodes)
    # Also compare Tail Node Removal (Remove node-063) for Jump Hash!
    # =========================================================================
    print("\nRunning Regime D: Node Failure / Churn Remapping (N = 64 -> 63)...")
    nodes_64 = [f"node-{i:03d}" for i in range(64)]
    nodes_drop_mid = [n for n in nodes_64 if n != "node-017"]
    nodes_drop_tail = nodes_64[:-1]
    test_keys = [f"shard_key:{i}" for i in range(100_000)]

    regime_d = []
    factories = [
        ("Classic Ring (1 vnode)", lambda ns: HashRing(ns, vnodes=1)),
        ("Ring (160 vnodes / Ketama)", lambda ns: HashRing(ns, vnodes=160)),
        ("Rendezvous (HRW)", lambda ns: RendezvousHash(ns)),
        ("Maglev (M=65537)", lambda ns: MaglevHash(ns, table_size=65537)),
        ("Jump Consistent Hash", lambda ns: JumpHashRouter(ns)),
    ]

    for name, fn in factories:
        r_before = fn(nodes_64)
        r_mid = fn(nodes_drop_mid)
        r_tail = fn(nodes_drop_tail)

        moved_mid = 0
        moved_tail = 0
        for k in test_keys:
            b = r_before.lookup(k)
            if r_mid.lookup(k) != b:
                moved_mid += 1
            if r_tail.lookup(k) != b:
                moved_tail += 1

        row = {
            "algorithm": name,
            "theoretical_opt_pct": round(100.0 / 64.0, 4),
            "mid_node_removal_remap_pct": round((moved_mid / len(test_keys)) * 100.0, 3),
            "tail_node_removal_remap_pct": round((moved_tail / len(test_keys)) * 100.0, 3),
        }
        regime_d.append(row)
        print(
            f"  {name:28s} | Mid-node drop: {row['mid_node_removal_remap_pct']:6.3f}% | "
            f"Tail-node drop: {row['tail_node_removal_remap_pct']:6.3f}% (opt: 1.5625%)"
        )

    results["regime_d_node_failure"] = regime_d

    # Save JSON + CSVs
    with open(os.path.join(out_dir, "results.json"), "w") as f:
        json.dump(results, f, indent=2)

    for key, rows in results.items():
        if not rows:
            continue
        csv_path = os.path.join(out_dir, f"{key}.csv")
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    print("\nSaved results.json and CSV files to", out_dir)
    return results

