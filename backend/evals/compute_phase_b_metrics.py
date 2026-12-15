"""
Deterministic Phase B latency (p50/p95), token, and cost calculator from eval CSVs.
Computes percentiles directly via numpy.percentile without relying on external dashboards.
"""

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np


def compute_csv_metrics(
    csv_path: Path,
    *,
    input_price_per_1m: float = 0.0,
    output_price_per_1m: float = 0.0,
) -> Dict[str, Any]:
    """Compute p50/p95 latencies, mean tokens, and cost per request from an eval CSV."""
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError(f"No rows found in {csv_path}")

    latencies_ms = [float(r["latency_ms"]) for r in rows]
    input_tokens = [int(float(r.get("input_tokens") or 0)) for r in rows]
    output_tokens = [int(float(r.get("output_tokens") or 0)) for r in rows]
    total_tokens = [i + o for i, o in zip(input_tokens, output_tokens)]
    passes = [str(r.get("pass", "")).strip().lower() == "true" for r in rows]

    p50, p95 = np.percentile(latencies_ms, [50, 95])
    avg_in = float(np.mean(input_tokens))
    avg_out = float(np.mean(output_tokens))
    avg_tot = float(np.mean(total_tokens))

    if input_price_per_1m > 0.0 or output_price_per_1m > 0.0:
        avg_cost = (avg_in / 1_000_000.0) * input_price_per_1m + (
            avg_out / 1_000_000.0
        ) * output_price_per_1m
        total_cost = (sum(input_tokens) / 1_000_000.0) * input_price_per_1m + (
            sum(output_tokens) / 1_000_000.0
        ) * output_price_per_1m
        cost_label = f"${avg_cost:.5f} / req"
    else:
        avg_cost = 0.0
        total_cost = 0.0
        cost_label = "free tier ($0.00 — NVIDIA NIM credits)"

    return {
        "csv": str(csv_path),
        "n": len(rows),
        "passed": sum(passes),
        "p50_ms": round(float(p50), 2),
        "p95_ms": round(float(p95), 2),
        "mean_ms": round(float(np.mean(latencies_ms)), 2),
        "min_ms": round(float(np.min(latencies_ms)), 2),
        "max_ms": round(float(np.max(latencies_ms)), 2),
        "avg_input_tokens": round(avg_in, 1),
        "avg_output_tokens": round(avg_out, 1),
        "avg_total_tokens": round(avg_tot, 1),
        "total_input_tokens": sum(input_tokens),
        "total_output_tokens": sum(output_tokens),
        "avg_cost_usd": round(avg_cost, 6),
        "total_cost_usd": round(total_cost, 6),
        "cost_per_request": cost_label,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Phase B p50/p95 & cost metrics from CSVs")
    parser.add_argument("csv_files", nargs="+", type=Path, help="Eval CSV file path(s)")
    parser.add_argument("--in-price-per-1m", type=float, default=0.0)
    parser.add_argument("--out-price-per-1m", type=float, default=0.0)
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    results: List[Dict[str, Any]] = [
        compute_csv_metrics(
            p,
            input_price_per_1m=args.in_price_per_1m,
            output_price_per_1m=args.out_price_per_1m,
        )
        for p in args.csv_files
    ]
    if args.json:
        print(json.dumps(results, indent=2))
        return

    print("| CSV | n | p50 (ms) | p95 (ms) | Avg Tokens (in / out / total) | Cost / Req |")
    print("| :--- | :---: | :---: | :---: | :---: | :--- |")
    for m in results:
        print(
            f"| `{Path(m['csv']).name}` | `{m['n']}` | `{m['p50_ms']:.2f}` | `{m['p95_ms']:.2f}` | "
            f"`{m['avg_input_tokens']:.1f} / {m['avg_output_tokens']:.1f} / {m['avg_total_tokens']:.1f}` | "
            f"{m['cost_per_request']} |"
        )


if __name__ == "__main__":
    main()
