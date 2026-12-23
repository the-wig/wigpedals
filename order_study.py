"""Check whether candidate order changes the hexagon pattern.

I compare the occupied regions from forward, reverse, and seeded-shuffle runs
at each depth.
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
    """Return the occupied region through ``depth``."""
    return unary_union(
        [
            Polygon(hexagon.vertices)
            for hexagon in hexagons
            if hexagon.generation <= depth
        ]
    )


def _difference(first, second) -> tuple[float, float]:
    """Return the symmetric-difference area and its share of the larger region."""
    absolute = first.symmetric_difference(second).area
    larger = max(first.area, second.area)
    return absolute, absolute / larger if larger > 0 else 0.0


def compare_orders(depth: int, seed: int = 2027) -> tuple[Runs, dict[str, float]]:
    """Run all three orders and compare each final region with the forward run."""
    results = {
        order: generate(depth, candidate_order=order, seed=seed) for order in ORDERS
    }
    reference = _region(results["forward"][0], depth)
    differences = {
        order: _difference(reference, _region(result[0], depth))[0]
        for order, result in results.items()
    }
    return results, differences


def depth_rows(results: Runs, depth: int, seed: int) -> list[dict]:
    """Build one summary row for each order and depth.

    Growth only adds hexagons, so generations 0 through ``d`` match a run
    stopped at depth ``d``.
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


def _write_csv(
    output: Path, results: Runs, rows: list[dict], depth: int, seed: int
) -> None:
    """Save the per-depth results and rejected centers as CSV files."""
    with (output / "generation_counts.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=COUNT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    with (output / "rejected_candidates.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["order", "max_depth", "seed", "generation", "center_x", "center_y"]
        )
        for order, (_, counts, _) in results.items():
            for count in counts:
                for x, y in count.rejected_centers:
                    writer.writerow([order, depth, seed, count.generation, x, y])


def _plot(output: Path, results: Runs, rows: list[dict], depth: int, seed: int) -> None:
    """Plot accepted counts, rejected centers, and footprint differences."""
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
            # Open markers make overlapping rejected centers easier to see.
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
        ylabel="Fraction of larger footprint",
    )
    # Keep the axis from zooming in on tiny rounding differences.
    largest = max(row["relative_symmetric_difference"] for row in rows)
    difference_axis.set_ylim(-0.0005, max(0.01, 1.1 * largest))
    for axis in (count_axis, difference_axis):
        axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    for axis in axes:
        axis.grid(True, alpha=0.25)
        if axis.get_legend_handles_labels()[0]:
            axis.legend(frameon=False)
    truncated = any(run[2] for run in results.values())
    warning = " (incomplete: safety limit reached)" if truncated else ""
    figure.suptitle(f"Candidate-order comparison, depth={depth}, seed={seed}{warning}")
    figure.savefig(output, dpi=170)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    """Run the order comparison and save its tables and plot."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=4, help="last generation to try")
    parser.add_argument(
        "--seed", type=int, default=2027, help="seed for shuffled order"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("results/order-study"),
        help="directory for the CSV files and plot",
    )
    args = parser.parse_args(argv)
    if args.depth < 0:
        parser.error("--depth must be zero or greater")

    args.out.mkdir(parents=True, exist_ok=True)
    results, _ = compare_orders(args.depth, args.seed)
    rows = depth_rows(results, args.depth, args.seed)
    _write_csv(args.out, results, rows, args.depth, args.seed)
    _plot(args.out / "order_comparison.png", results, rows, args.depth, args.seed)

    print(f"Depth {args.depth}; shuffle seed {args.seed}")
    print("order    depth  accepted  rejected   sum area  abs. diff  rel. diff")
    for row in rows:
        print(
            f"{row['order']:<8} {row['generation']:>5} {row['accepted']:>9} "
            f"{row['rejected']:>9} {row['cumulative_area']:>11.6f} "
            f"{row['symmetric_difference_area']:>10.3g} "
            f"{row['relative_symmetric_difference']:>10.3g}"
        )
    if any(run[2] for run in results.values()):
        print("Note: a run hit the safety limit, so the comparison is incomplete.")
    print(f"Saved files to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
