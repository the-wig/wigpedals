import math

import numpy as np
import pytest
from shapely.geometry import Polygon, box

from order_study import compare_orders, depth_rows
from wigpedals import (
    OVERLAP_TOLERANCE,
    Hexagon,
    _overlaps,
    generate,
    hexagon_area,
    nominal_candidate_count,
    place_child,
)

ORDERS = ("forward", "reverse", "shuffle")
ROOTS = [(1.0, 0.0), (0.4, 0.0), (2.3, 0.71), (1.0, 2.2)]


def _significant(first, second):
    """Independent statement of the collision policy, used to check the generator."""
    return first.intersection(second).area > OVERLAP_TOLERANCE * min(
        first.area, second.area
    )


def _assert_placement(parent, child):
    edge = child.attachment_edge
    midpoint = (parent.vertices[edge] + parent.vertices[(edge + 1) % 6]) / 2
    phi = parent.angle + edge * math.pi / 3 + math.pi / 6
    normal = np.array((math.cos(phi), math.sin(phi)))

    assert math.isclose(child.side, parent.side / math.sqrt(3))
    assert np.allclose(child.vertices[0], midpoint, rtol=0, atol=1e-12)
    assert np.allclose(
        np.array(child.center) - midpoint, child.side * normal, rtol=0, atol=1e-12
    )
    # Compare directions so that angles differing by 2*pi agree.
    assert math.isclose(math.cos(child.angle - phi - math.pi), 1.0)


def _all_pairs_reference(depth, side, angle):
    """Forward-order growth with every pair checked and no spatial filter."""
    root = Hexagon(0, 0, (0.0, 0.0), side, angle)
    nodes, polygons, frontier = [root], [Polygon(root.vertices)], [root]
    for generation in range(depth):
        edges = range(6) if generation == 0 else (1, 2, 3, 4)
        next_frontier = []
        for parent in frontier:
            for edge in edges:
                child = place_child(parent, edge, len(nodes))
                polygon = Polygon(child.vertices)
                if not any(_significant(polygon, previous) for previous in polygons):
                    nodes.append(child)
                    polygons.append(polygon)
                    next_frontier.append(child)
        frontier = next_frontier
    return nodes


def test_hexagon_area_formula():
    assert math.isclose(hexagon_area(2.0), 6 * math.sqrt(3))
    assert math.isclose(
        Polygon(Hexagon(0, 0, (0.0, 0.0), 2.0, 0.3).vertices).area, hexagon_area(2)
    )


def _collides(first, second):
    return _overlaps(first, second, first.area, second.area)


@pytest.mark.parametrize(
    "other, expected",
    [
        (box(2, 0, 3, 1), False),  # gap
        (box(1, 1, 2, 2), False),  # shared vertex
        (box(1, 0, 2, 1), False),  # shared edge
        (box(0.5, 0, 1.5, 1), True),  # clear overlap
        (box(1 - OVERLAP_TOLERANCE / 10, 0, 2, 1), False),  # sliver below tolerance
        (box(1 - OVERLAP_TOLERANCE * 10, 0, 2, 1), True),  # sliver above tolerance
    ],
)
def test_collision_policy_on_unit_squares(other, expected):
    assert _collides(box(0, 0, 1, 1), other) is expected


def test_collision_tolerance_is_relative_to_the_smaller_area():
    large, small = box(0, 0, 100, 100), box(100 - 1e-8, 0, 101 - 1e-8, 1)
    assert _collides(large, small)


@pytest.mark.parametrize("edge", [-1, 6, 1.5, True])
def test_invalid_edge_is_rejected(edge):
    with pytest.raises(ValueError, match="edge"):
        place_child(Hexagon(0, 0, (0.0, 0.0), 1.0, 0.0), edge, node_id=1)


@pytest.mark.parametrize("order", ORDERS)
def test_shallower_run_is_a_prefix_of_a_deeper_run(order):
    """The experiment relies on this to compare every depth from one run."""
    deep, _, _ = generate(depth=5, candidate_order=order, seed=31)
    for depth in range(5):
        shallow, _, _ = generate(depth=depth, candidate_order=order, seed=31)
        assert shallow == [node for node in deep if node.generation <= depth]


@pytest.mark.parametrize("edge", range(6))
def test_child_placement_on_each_edge(edge):
    parent = Hexagon(0, 0, (0.3, -0.2), 1.7, 0.43)
    child = place_child(parent, edge, node_id=1)

    _assert_placement(parent, child)
    assert not _significant(Polygon(parent.vertices), Polygon(child.vertices))


def test_unfiltered_tree_count_and_area():
    for generation in range(1, 5):
        count = nominal_candidate_count(generation)
        area = count * hexagon_area(3 ** (-generation / 2))
        assert count == 6 * 4 ** (generation - 1)
        assert math.isclose(area, 2 * hexagon_area(1) * (4 / 3) ** (generation - 1))


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("side, angle", ROOTS)
def test_construction_invariants(order, side, angle):
    nodes, _, truncated = generate(
        depth=4, initial_side=side, initial_angle=angle, candidate_order=order, seed=31
    )
    assert not truncated
    by_id = {node.node_id: node for node in nodes}
    assert len(by_id) == len(nodes)
    assert [node for node in nodes if node.generation == 0] == nodes[:1]
    assert math.isclose(nodes[0].side, side)
    assert math.isclose(nodes[0].angle, angle)

    for child in nodes[1:]:
        parent = by_id[child.parent_id]
        assert child.generation == parent.generation + 1
        assert child.attachment_edge in (
            range(6) if parent.generation == 0 else (1, 2, 3, 4)
        )
        _assert_placement(parent, child)

    polygons = [Polygon(node.vertices) for node in nodes]
    for index, polygon in enumerate(polygons):
        assert not any(_significant(polygon, previous) for previous in polygons[:index])


@pytest.mark.parametrize("order", ORDERS)
def test_generation_bookkeeping(order):
    nodes, counts, _ = generate(depth=4, candidate_order=order, seed=31)
    for count in counts:
        assert count.proposed == count.accepted + count.rejected
        assert count.accepted == sum(
            node.generation == count.generation for node in nodes
        )
        assert count.rejected == len(count.rejected_centers)


@pytest.mark.parametrize("side, angle", ROOTS)
def test_spatial_grid_matches_all_pairs_reference(side, angle):
    actual, _, _ = generate(depth=4, initial_side=side, initial_angle=angle)
    reference = _all_pairs_reference(4, side, angle)

    assert [(n.center, n.side, n.angle) for n in actual] == [
        (n.center, n.side, n.angle) for n in reference
    ]


def test_hexagons_fit_the_derived_bounding_disk():
    nodes, _, _ = generate(depth=5)
    radius = 1 + 5 / (2 * (math.sqrt(3) - 1))
    assert (
        max(np.linalg.norm(v) for node in nodes for v in node.vertices)
        <= radius + 1e-12
    )


def test_safety_limit_and_invalid_depth():
    nodes, _, truncated = generate(depth=5, max_hexagons=20)
    assert len(nodes) == 20
    assert truncated
    with pytest.raises(ValueError, match="depth"):
        generate(depth=-1)


@pytest.mark.parametrize("order", ORDERS)
def test_fixed_seed_reproduces_nodes_counts_and_rejections(order):
    assert generate(depth=4, candidate_order=order, seed=31) == generate(
        depth=4, candidate_order=order, seed=31
    )


def test_order_study_rows_cover_every_depth():
    results, differences = compare_orders(depth=3, seed=19)
    rows = depth_rows(results, depth=3, seed=19)

    assert differences["forward"] == 0.0
    assert [(r["order"], r["generation"]) for r in rows] == [
        (order, depth) for order in ORDERS for depth in range(4)
    ]
    for row in rows:
        assert row["symmetric_difference_area"] >= 0.0
        assert 0.0 <= row["relative_symmetric_difference"] <= 2.0
        nodes = results[row["order"]][0]
        expected = sum(n.area for n in nodes if n.generation <= row["generation"])
        assert math.isclose(row["cumulative_area"], expected)
