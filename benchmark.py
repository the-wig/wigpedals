"""Compare the spatial-grid generator with an all-pairs reference.

Run the default depth range with ``uv run python bench_grid.py``.
Choose a range with ``--min-depth`` and ``--max-depth``, or specific depths
with ``--depths 2 4 6``.
"""

from __future__ import annotations

import argparse
import statistics
import time
from collections.abc import Callable, Sequence
from functools import partial
from typing import TypeVar

from shapely.geometry import Polygon

from wigpedals import OVERLAP_TOLERANCE, Hexagon, generate, place_child

T = TypeVar("T")


def _all_pairs_reference(depth: int) -> list[Hexagon]:
    """Generate hexagons without the grid, checking every accepted polygon."""
    if isinstance(depth, bool) or int(depth) != depth or depth < 0:
        raise ValueError("depth must be a nonnegative integer")

    root = Hexagon(0, 0, (0.0, 0.0), 1.0, 0.0)
    nodes = [root]
    polygons = [(Polygon(root.vertices), root.area)]
    frontier = [root]

    # Keep the reference independent of the grid's spatial prefilter.
    for generation in range(int(depth)):
        edges = range(6) if generation == 0 else (1, 2, 3, 4)
        next_frontier = []
        for parent in frontier:
            for edge in edges:
                child = place_child(parent, edge, node_id=len(nodes))
                polygon = Polygon(child.vertices)
                area = polygon.area
                # Apply the same collision threshold against every accepted polygon.
                overlaps = any(
                    polygon.intersection(previous).area
                    > OVERLAP_TOLERANCE * min(area, previous_area)
                    for previous, previous_area in polygons
                )
                if overlaps:
                    continue

                nodes.append(child)
                polygons.append((polygon, area))
                next_frontier.append(child)
        frontier = next_frontier

    return nodes


def _timed(function: Callable[[], T], repeats: int) -> tuple[float, T]:
    """Return the median runtime and final result from repeated calls."""
    if isinstance(repeats, bool) or int(repeats) != repeats or repeats < 1:
        raise ValueError("repeats must be a positive integer")

    elapsed = []
    results = []
    for _ in range(int(repeats)):
        start = time.perf_counter()
        results.append(function())
        elapsed.append(time.perf_counter() - start)

    return statistics.median(elapsed), results[-1]


def _node_keys(nodes: list[Hexagon]) -> list[tuple[tuple[float, float], float, float]]:
    """Return the geometry fields used to compare both generation results."""
    return [(node.center, node.side, node.angle) for node in nodes]


def _run_benchmark(depths: Sequence[int], repeats: int) -> int:
    """Print timings and return nonzero if the two generators disagree."""
    print("depth  accepted  grid median  all-pairs median  speedup  identical")
    all_identical = True

    for depth in depths:
        grid_seconds, (nodes, _, _) = _timed(partial(generate, depth), repeats)
        pairs_seconds, reference = _timed(partial(_all_pairs_reference, depth), repeats)
        identical = _node_keys(nodes) == _node_keys(reference)
        all_identical = all_identical and identical
        speedup = pairs_seconds / grid_seconds if grid_seconds else float("inf")

        print(
            f"{depth:>5}  {len(nodes):>8}  {grid_seconds:>11.3f}s  "
            f"{pairs_seconds:>15.3f}s  {speedup:>7.1f}x  {identical}"
        )

    return 0 if all_identical else 1


def main(argv: list[str] | None = None) -> int:
    """Parse benchmark options and compare grid and all-pairs timings."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--depths",
        type=int,
        nargs="+",
        metavar="DEPTH",
        help="benchmark these specific depths instead of a range",
    )
    parser.add_argument("--min-depth", type=int, help="first depth in the range")
    parser.add_argument("--max-depth", type=int, help="last depth in the range")
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args(argv)

    if args.depths is not None and (args.min_depth is not None or args.max_depth is not None):
        parser.error("--depths cannot be combined with --min-depth or --max-depth")
    if args.depths is not None:
        if any(depth < 0 for depth in args.depths):
            parser.error("all depths must be nonnegative")
        depths = args.depths
    else:
        min_depth = 4 if args.min_depth is None else args.min_depth
        max_depth = 7 if args.max_depth is None else args.max_depth
        if min_depth < 0:
            parser.error("--min-depth must be nonnegative")
        if max_depth < min_depth:
            parser.error("--max-depth must be at least --min-depth")
        depths = range(min_depth, max_depth + 1)

    if args.repeats < 1:
        parser.error("--repeats must be positive")

    return _run_benchmark(depths, args.repeats)


if __name__ == "__main__":
    raise SystemExit(main())
