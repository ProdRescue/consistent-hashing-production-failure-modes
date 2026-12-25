"""Load statistics shared by the simulation regimes."""

import numpy as np
def load_stats(counts: dict[str, int], nodes: list[str]) -> dict:
    vals = np.array([counts.get(n, 0) for n in nodes], dtype=float)
    mean = float(np.mean(vals))
    std = float(np.std(vals))
    mx = float(np.max(vals))
    mn = float(np.min(vals))
    p99 = float(np.percentile(vals, 99))
    return {
        "mean": round(mean, 2),
        "std": round(std, 2),
        "cv_pct": round((std / mean) * 100.0, 2) if mean > 0 else 0.0,
        "max_to_avg": round(mx / mean, 4) if mean > 0 else 0.0,
        "min_to_avg": round(mn / mean, 4) if mean > 0 else 0.0,
        "p99_to_avg": round(p99 / mean, 4) if mean > 0 else 0.0,
    }

