"""Compare greedy non-overlapping growth under three candidate-processing orders.

At every depth d, each order's footprint (all accepted hexagons of generations
0..d) is compared with the forward footprint at the same depth. This compares
occupied regions, not the identities of individual hexagons.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from shapely.geometry import Polygon
from shapely.ops import unary_union

from wigpedals import GenerationCount, Hexagon, generate

ORDERS = ("forward", "reverse", "shuffle")
COLORS = {"forward": "#3366aa", "reverse": "#cc5533", "shuffle": "#448855"}
MARKERS = {"forward": "o", "reverse": "s", "shuffle": "^"}
COUNT_FIELDS = [
    "order",
    "max_depth",
    "seed",
    "generation",
    "proposed",
    "accepted",
    "rejected",
    "generation_area",
    "cumulative_area",
    "symmetric_difference_area",
    "relative_symmetric_difference",
    "truncated",
]
Run = tuple[list[Hexagon], list[GenerationCount], bool]
Runs = dict[str, Run]


def _region(hexagons: list[Hexagon], depth: int):
    """Return the footprint of generations 0 through depth."""
    return unary_union(
        [Polygon(hexagon.vertices) for hexagon in hexagons if hexagon.generation <= depth]
    )


def _difference(first, second) -> tuple[float, float]:
    """Return absolute and relative symmetric-difference area."""
    absolute = first.symmetric_difference(second).area
    larger = max(first.area, second.area)
    return absolute, absolute / larger if larger > 0 else 0.0


def compare_orders(depth: int, seed: int = 2027) -> tuple[Runs, dict[str, float]]:
    """Run each order and return the absolute difference from forward at full depth."""
    results = {order: generate(depth, candidate_order=order, seed=seed) for order in ORDERS}
    reference = _region(results["forward"][0], depth)
    differences = {
        order: _difference(reference, _region(result[0], depth))[0]
        for order, result in results.items()
    }
    return results, differences


def depth_rows(results: Runs, depth: int, seed: int) -> list[dict]:
    """Return one row per order per depth.

    Each run is generated once to the maximum depth. Its generations 0..d are
    taken to be the depth-d construction, which holds because growth is
    breadth-first and deeper generations never remove earlier hexagons.
    """
    references = [_region(results["forward"][0], d) for d in range(depth + 1)]
    rows = []
    for order, (hexagons, counts, truncated) in results.items():
        by_generation = {count.generation: count for count in counts}
        cumulative_area = 0.0
        for d in range(depth + 1):
            count = by_generation.get(d)
            generation_area = sum(h.area for h in hexagons if h.generation == d)
            cumulative_area += generation_area
            absolute, relative = _difference(references[d], _region(hexagons, d))
            rows.append(
                {
                    "order": order,
                    "max_depth": depth,
                    "seed": seed,
                    "generation": d,
                    "proposed": count.proposed if count else 0,
                    "accepted": count.accepted if count else 0,
                    "rejected": count.rejected if count else 0,
                    "generation_area": generation_area,
                    "cumulative_area": cumulative_area,
                    "symmetric_difference_area": absolute,
                    "relative_symmetric_difference": relative,
                    "truncated": truncated,
                }
            )
    return rows


def _write_csv(output: Path, results: Runs, rows: list[dict], depth: int, seed: int) -> None:
    with (output / "generation_counts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COUNT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    with (output / "rejected_candidates.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["order", "max_depth", "seed", "generation", "center_x", "center_y"])
        for order, (_, counts, _) in results.items():
            for count in counts:
                for x, y in count.rejected_centers:
                    writer.writerow([order, depth, seed, count.generation, x, y])


def _plot(output: Path, results: Runs, rows: list[dict], depth: int, seed: int) -> None:
    figure, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)
    count_axis, rejected_axis, difference_axis = axes

    for order, (_, counts, _) in results.items():
        style = {"marker": MARKERS[order], "color": COLORS[order], "label": order}
        order_rows = [row for row in rows if row["order"] == order]
        generations = [row["generation"] for row in order_rows]
        count_axis.plot(generations, [row["accepted"] for row in order_rows], **style)
        if order != "forward":
            relative = [row["relative_symmetric_difference"] for row in order_rows]
            difference_axis.plot(generations, relative, **style)
        rejected = [center for count in counts for center in count.rejected_centers]
        if rejected:
            x, y = zip(*rejected)
            # Hollow markers keep coincident points from different orders visible.
            rejected_axis.scatter(
                x,
                y,
                marker=MARKERS[order],
                facecolors="none",
                edgecolors=COLORS[order],
                label=order,
            )

    count_axis.set(title="Accepted by generation", xlabel="Generation", ylabel="Count")
    rejected_axis.set(title="Rejected candidate centers", xlabel="x", ylabel="y")
    rejected_axis.set_aspect("equal", adjustable="datalim")
    difference_axis.set(
        title="Footprint difference from forward",
        xlabel="Depth",
        ylabel="Relative symmetric-difference area",
    )
    # A minimum axis height keeps floating-point noise from looking like a real difference.
    largest = max(row["relative_symmetric_difference"] for row in rows)
    difference_axis.set_ylim(-0.0005, max(0.01, 1.1 * largest))
    for axis in (count_axis, difference_axis):
        axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    for axis in axes:
        axis.grid(True, alpha=0.25)
        if axis.get_legend_handles_labels()[0]:
            axis.legend(frameon=False)
    truncated = any(run[2] for run in results.values())
    warning = " (TRUNCATED: incomplete comparison)" if truncated else ""
    figure.suptitle(f"Candidate-order comparison, depth={depth}, seed={seed}{warning}")
    figure.savefig(output, dpi=170)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=4)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--out", type=Path, default=Path("results/order-study"))
    args = parser.parse_args(argv)
    if args.depth < 0:
        parser.error("--depth must be nonnegative")

    args.out.mkdir(parents=True, exist_ok=True)
    results, _ = compare_orders(args.depth, args.seed)
    rows = depth_rows(results, args.depth, args.seed)
    _write_csv(args.out, results, rows, args.depth, args.seed)
    _plot(args.out / "order_comparison.png", results, rows, args.depth, args.seed)

    print(f"max depth={args.depth}, seed={args.seed}")
    print("order    depth  accepted  rejected  total area  abs. diff  rel. diff")
    for row in rows:
        print(
            f"{row['order']:<8} {row['generation']:>5} {row['accepted']:>9} "
            f"{row['rejected']:>9} {row['cumulative_area']:>11.6f} "
            f"{row['symmetric_difference_area']:>10.3g} "
            f"{row['relative_symmetric_difference']:>10.3g}"
        )
    if any(run[2] for run in results.values()):
        print("WARNING: at least one run hit the safety limit; the comparison is incomplete.")
    print(f"Results: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
