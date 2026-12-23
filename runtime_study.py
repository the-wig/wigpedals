"""Measure how generation runtime scales with requested depth."""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from wigpedals import generate


@dataclass(frozen=True, slots=True)
class RuntimeSample:
    """Timing summary and accepted-node count for one depth.

    Attributes:
        depth: Requested generation depth.
        repeats: Number of runs at this depth.
        median_seconds: Median generation time across those runs.
        minimum_seconds: Shortest generation time across those runs.
        accepted_hexagons: Number of hexagons returned by the generator.
    """

    depth: int
    repeats: int
    median_seconds: float
    minimum_seconds: float
    accepted_hexagons: int


def benchmark_runtime(max_depth: int, repeats: int = 5) -> list[RuntimeSample]:
    """Measure generation depths from zero through ``max_depth``.

    Runs every depth from zero through ``max_depth`` ``repeats`` times with
    the generator's default settings. Returns median and minimum elapsed time
    and the accepted hexagon count for each depth.

    Raises:
        ValueError: If ``max_depth`` is negative or ``repeats`` is less than one.
    """
    if isinstance(max_depth, bool) or int(max_depth) != max_depth or max_depth < 0:
        raise ValueError("max_depth must be a nonnegative integer")
    if isinstance(repeats, bool) or int(repeats) != repeats or repeats < 1:
        raise ValueError("repeats must be a positive integer")

    samples = []
    for depth in range(int(max_depth) + 1):
        elapsed = []
        accepted_hexagons = 0
        for _ in range(int(repeats)):
            # Keep setup and output formatting outside the measured interval.
            start = time.perf_counter()
            hexagons, _, _ = generate(depth)
            elapsed.append(time.perf_counter() - start)
            accepted_hexagons = len(hexagons)
        samples.append(
            RuntimeSample(
                depth=depth,
                repeats=int(repeats),
                median_seconds=statistics.median(elapsed),
                minimum_seconds=min(elapsed),
                accepted_hexagons=accepted_hexagons,
            )
        )
    return samples


def write_samples(samples: list[RuntimeSample], output: Path) -> None:
    """Write runtime samples to ``output`` as CSV.

    The CSV includes depth, repeat count, median and minimum seconds, and
    accepted hexagon count. Creates parent directories when needed and
    replaces an existing output file.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "depth",
                "repeats",
                "median_seconds",
                "minimum_seconds",
                "accepted_hexagons",
            ),
        )
        writer.writeheader()
        for sample in samples:
            writer.writerow(
                {
                    "depth": sample.depth,
                    "repeats": sample.repeats,
                    "median_seconds": f"{sample.median_seconds:.9f}",
                    "minimum_seconds": f"{sample.minimum_seconds:.9f}",
                    "accepted_hexagons": sample.accepted_hexagons,
                }
            )


def main(argv: list[str] | None = None) -> int:
    """Run the runtime study command-line interface.

    Returns zero after writing the CSV and printing the timing summary.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-depth", type=int, default=7)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("results/runtime_scaling.csv"))
    args = parser.parse_args(argv)
    if args.max_depth < 0:
        parser.error("--max-depth must be nonnegative")
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    samples = benchmark_runtime(args.max_depth, args.repeats)
    write_samples(samples, args.out)
    print("depth  accepted  median seconds  minimum seconds")
    for sample in samples:
        print(
            f"{sample.depth:>5}  {sample.accepted_hexagons:>8}  "
            f"{sample.median_seconds:>14.6f}  {sample.minimum_seconds:>15.6f}"
        )
    print(f"Results: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
