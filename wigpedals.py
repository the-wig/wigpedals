"""A small model for exploring recursive hexagon growth."""

from __future__ import annotations

import argparse
import math
import random
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from shapely.geometry import Polygon

SQRT3 = math.sqrt(3.0)
OVERLAP_TOLERANCE = 1e-10
MAX_HEXAGONS = 200_000
# Vertex 0 is the attachment point, so these four edges remain available.
CHILD_EDGES = (1, 2, 3, 4)
CandidateOrder = Literal["forward", "reverse", "shuffle"]


def hexagon_area(side: float) -> float:
    """Area of a regular hexagon with side length ``side``."""
    side = float(side)
    if not math.isfinite(side) or side <= 0:
        raise ValueError("side must be finite and positive")
    return 3.0 * SQRT3 * side**2 / 2.0


@dataclass(frozen=True, slots=True)
class Hexagon:
    """A regular hexagon and its place in the growth tree."""

    node_id: int
    generation: int
    center: tuple[float, float]
    side: float
    angle: float
    parent_id: int | None = None
    attachment_edge: int | None = None

    def __post_init__(self) -> None:
        center = tuple(float(value) for value in self.center)
        side = float(self.side)
        angle = float(self.angle)
        if len(center) != 2 or not all(math.isfinite(value) for value in center):
            raise ValueError("center must contain two finite coordinates")
        if not math.isfinite(side) or side <= 0:
            raise ValueError("side must be finite and positive")
        if not math.isfinite(angle):
            raise ValueError("angle must be finite")
        object.__setattr__(self, "center", center)
        object.__setattr__(self, "side", side)
        object.__setattr__(self, "angle", angle)

    @property
    def vertices(self) -> np.ndarray:
        # The angle marks vertex 0; the other vertices are spaced by 60 degrees.
        phases = self.angle + np.arange(6) * math.pi / 3.0
        x, y = self.center
        return np.column_stack(
            (x + self.side * np.cos(phases), y + self.side * np.sin(phases))
        )

    @property
    def area(self) -> float:
        return hexagon_area(self.side)


@dataclass(slots=True)
class GenerationCount:
    """Counts proposals and outcomes, and keeps rejected centers for the study."""

    generation: int
    proposed: int = 0
    accepted: int = 0
    rejected: int = 0
    rejected_centers: list[tuple[float, float]] = field(default_factory=list)


class PolygonGrid:
    """Index polygon bounds so distant polygons can be skipped."""

    def __init__(self, cell_size: float) -> None:
        self.cell_size = cell_size
        self.polygons: list[Polygon] = []
        self.areas: list[float] = []
        self.bounds: list[tuple[float, float, float, float]] = []
        self.cells: dict[tuple[int, int], list[int]] = {}

    def _keys(
        self, bounds: tuple[float, float, float, float]
    ) -> Iterator[tuple[int, int]]:
        min_x, min_y, max_x, max_y = bounds
        # Include boundary cells so even touching boxes share a cell.
        for x in range(
            math.floor(min_x / self.cell_size), math.floor(max_x / self.cell_size) + 1
        ):
            for y in range(
                math.floor(min_y / self.cell_size),
                math.floor(max_y / self.cell_size) + 1,
            ):
                yield x, y

    def add(self, polygon: Polygon) -> None:
        index = len(self.polygons)
        bounds = polygon.bounds
        self.polygons.append(polygon)
        self.areas.append(polygon.area)
        self.bounds.append(bounds)
        for key in self._keys(bounds):
            self.cells.setdefault(key, []).append(index)

    def nearby(self, polygon: Polygon) -> Iterator[tuple[Polygon, float]]:
        bounds = polygon.bounds
        indices: set[int] = set()
        for key in self._keys(bounds):
            indices.update(self.cells.get(key, ()))

        # Shared cells are only a shortlist; check bounds before calling Shapely.
        min_x, min_y, max_x, max_y = bounds
        for index in indices:
            other_min_x, other_min_y, other_max_x, other_max_y = self.bounds[index]
            if (
                max_x >= other_min_x
                and other_max_x >= min_x
                and max_y >= other_min_y
                and other_max_y >= min_y
            ):
                yield self.polygons[index], self.areas[index]


def nominal_candidate_count(generation: int) -> int:
    """Count nodes in the unfiltered tree; this is not the accepted count."""
    if isinstance(generation, bool) or int(generation) != generation or generation < 0:
        raise ValueError("generation must be a nonnegative integer")
    # The root has six children; after that, each node has four possible edges.
    return 1 if generation == 0 else 6 * 4 ** (generation - 1)


def place_child(parent: Hexagon, edge: int, node_id: int) -> Hexagon:
    """Place a child at the edge midpoint, scaled by 1/sqrt(3)."""
    if isinstance(edge, bool) or int(edge) != edge or not 0 <= edge < 6:
        raise ValueError("edge must be an integer from 0 through 5")

    vertices = parent.vertices
    midpoint = (vertices[edge] + vertices[(edge + 1) % 6]) / 2.0
    normal_angle = parent.angle + edge * math.pi / 3.0 + math.pi / 6.0
    normal = np.array((math.cos(normal_angle), math.sin(normal_angle)))
    child_side = parent.side / SQRT3
    # The center moves outward, while vertex 0 points back to the shared midpoint.
    child_angle = normal_angle + math.pi
    center = midpoint + child_side * normal

    return Hexagon(
        node_id=node_id,
        generation=parent.generation + 1,
        center=(float(center[0]), float(center[1])),
        side=child_side,
        angle=child_angle,
        parent_id=parent.node_id,
        attachment_edge=edge,
    )


def _overlaps(
    candidate: Polygon,
    previous: Polygon,
    candidate_area: float,
    previous_area: float,
) -> bool:
    """Return True if the intersection exceeds the relative area tolerance.

    This is a floating-point criterion, not a proof of exactly zero overlap.
    """
    area = candidate.intersection(previous).area
    # Treat a very small computed sliver as contact, not a collision.
    return area > OVERLAP_TOLERANCE * min(candidate_area, previous_area)


def generate(
    depth: int,
    max_hexagons: int = MAX_HEXAGONS,
    *,
    initial_side: float = 1.0,
    initial_angle: float = 0.0,
    candidate_order: CandidateOrder = "forward",
    seed: int = 2027,
) -> tuple[list[Hexagon], list[GenerationCount], bool]:
    """Grow through ``depth`` and return hexagons, counts, and truncation status.

    Growth is breadth-first. ``candidate_order`` changes the order within a
    generation; a shuffled order uses a local random generator and ``seed``.
    Only accepted children become parents in the next generation.
    """
    if isinstance(depth, bool) or int(depth) != depth or depth < 0:
        raise ValueError("depth must be a nonnegative integer")
    if (
        isinstance(max_hexagons, bool)
        or int(max_hexagons) != max_hexagons
        or max_hexagons < 1
    ):
        raise ValueError("max_hexagons must be a positive integer")
    depth = int(depth)
    max_hexagons = int(max_hexagons)
    if (
        isinstance(initial_side, bool)
        or not math.isfinite(initial_side)
        or initial_side <= 0
    ):
        raise ValueError("initial_side must be finite and positive")
    if isinstance(initial_angle, bool) or not math.isfinite(initial_angle):
        raise ValueError("initial_angle must be finite")
    initial_side = float(initial_side)
    initial_angle = float(initial_angle)
    if candidate_order not in ("forward", "reverse", "shuffle"):
        raise ValueError("candidate_order must be 'forward', 'reverse', or 'shuffle'")
    if isinstance(seed, bool) or int(seed) != seed:
        raise ValueError("seed must be an integer")
    seed = int(seed)

    root = Hexagon(0, 0, (0.0, 0.0), initial_side, initial_angle)
    hexagons = [root]
    polygon_grid = PolygonGrid(cell_size=float(initial_side))
    polygon_grid.add(Polygon(root.vertices))
    counts = [GenerationCount(0, proposed=1, accepted=1)]
    frontier = [root]
    truncated = False
    rng = random.Random(seed)

    for generation in range(depth):
        next_frontier: list[Hexagon] = []
        count = GenerationCount(generation + 1)
        # The root can use all six edges; later nodes skip the two at vertex 0.
        edges = range(6) if generation == 0 else CHILD_EDGES
        candidates = [(parent, edge) for parent in frontier for edge in edges]
        # The greedy rule can depend on order, so keep the chosen order explicit.
        if candidate_order == "reverse":
            candidates.reverse()
        elif candidate_order == "shuffle":
            rng.shuffle(candidates)

        for parent, edge in candidates:
            if len(hexagons) >= max_hexagons:
                truncated = True
                break

            count.proposed += 1
            child = place_child(parent, edge, len(hexagons))
            polygon = Polygon(child.vertices)
            candidate_area = polygon.area
            if any(
                _overlaps(polygon, previous, candidate_area, previous_area)
                for previous, previous_area in polygon_grid.nearby(polygon)
            ):
                count.rejected += 1
                count.rejected_centers.append(child.center)
                continue

            # Only accepted children become parents in the next generation.
            count.accepted += 1
            hexagons.append(child)
            polygon_grid.add(polygon)
            next_frontier.append(child)

        counts.append(count)
        frontier = next_frontier
        if truncated or not frontier:
            break

    return hexagons, counts, truncated


def plot_growth(hexagons: list[Hexagon], output: Path) -> None:
    """Save a single plot colored by generation."""
    output.parent.mkdir(parents=True, exist_ok=True)
    polygons = [node.vertices for node in hexagons]
    generations = np.asarray([node.generation for node in hexagons])

    figure, axis = plt.subplots(figsize=(8, 7), constrained_layout=True)
    collection = PolyCollection(
        polygons,
        array=generations,
        cmap="viridis",
        edgecolors="black",
        linewidths=0.35,
    )
    axis.add_collection(collection)
    axis.autoscale_view()
    axis.set_aspect("equal", adjustable="box")
    axis.set_xlabel("x (root side length = 1)")
    axis.set_ylabel("y (root side length = 1)")
    axis.set_title(f"Recursive hexagon growth: {len(hexagons)} accepted")
    axis.grid(True, linewidth=0.4, alpha=0.25)
    figure.colorbar(collection, ax=axis, label="Generation")
    figure.savefig(output, dpi=180)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--depth", type=int, default=4, help="last generation to attempt"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("results/growth.png"),
        help="output figure path",
    )
    args = parser.parse_args(argv)
    if args.depth < 0:
        parser.error("--depth must be nonnegative")

    hexagons, counts, truncated = generate(args.depth)
    areas = {count.generation: 0.0 for count in counts}
    for node in hexagons:
        areas[node.generation] += node.area

    print("gen  nominal  proposed  accepted  rejected  accepted area")
    for count in counts:
        print(
            f"{count.generation:>3}  "
            f"{nominal_candidate_count(count.generation):>7}  "
            f"{count.proposed:>8}  {count.accepted:>8}  "
            f"{count.rejected:>8}  {areas[count.generation]:>13.8f}"
        )

    plot_growth(hexagons, args.out)
    print(f"Accepted total: {len(hexagons)}")
    if truncated:
        print(f"Stopped at the {MAX_HEXAGONS:,}-hexagon safety limit.")
    print(f"Figure: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
