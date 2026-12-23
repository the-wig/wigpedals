# Wigpedals

How fast can hexagons grow when overlapping placements are rejected?

Each child is attached to the midpoint of a parent edge, points outward, and
has side length \(s/\sqrt{3}\). Since a regular hexagon has area
\[
A(s)=\frac{3\sqrt{3}}{2}s^2,
\]
each child has one third of its parent's area. The root proposes six
children; later hexagons propose four.

Without collisions, generation \(g\geq1\) would contain
\[
N_g=6\cdot4^{g-1}
\]
hexagons. Their total area would be
\[
N_g\frac{A_0}{3^g}
=2A_0\left(\frac43\right)^{g-1}.
\]
So the sum of candidate areas grows by \(4/3\) per generation. It is not the
area of the occupied region: candidates can overlap.

## Collision rule

Candidates are processed breadth-first. A candidate \(C\) is rejected if its
intersection with any already accepted hexagon \(P\) exceeds a relative
tolerance:
\[
\operatorname{area}(C\cap P)>
10^{-10}\min\bigl(\operatorname{area}(C),\operatorname{area}(P)\bigr).
\]
Only accepted hexagons produce children. The tolerance treats tiny computed
slivers as contact; this is a floating-point packing rule, not exact geometry.

## Depth 4

With root side length 1 and forward candidate order:

| Generation | Candidates without rejection | Tried | Accepted | Accepted area |
|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 2.5981 |
| 1 | 6 | 6 | 6 | 5.1962 |
| 2 | 24 | 24 | 18 | 5.1962 |
| 3 | 96 | 72 | 42 | 4.0415 |
| 4 | 384 | 168 | 90 | 2.8868 |

At generation 4, unfiltered candidates would contribute \(4.7407A_0\);
the accepted hexagons contribute \(2.8868\) area units. The difference is
the effect of collisions on this greedy construction, not a closed-form
growth law. The run accepts 157 hexagons in total.

![Depth-4 construction, colored by generation](results/growth.png)

Because acceptance is greedy, candidate order could change the pattern. In a
depth-4 check, forward, reverse, and seeded-shuffle orders produced footprints
whose largest relative symmetric difference was \(8.7\times10^{-16}\). That
is a result for this depth and seed, not an order-independence proof.

The model is planar and uses Shapely's floating-point polygon intersections.
It does not establish a fractal dimension or the limiting growth rate.

## Run

```bash
uv sync --extra dev
uv run pytest
uv run wigpedals --depth 4 --out results/growth.png
uv run python order_study.py --depth 4 --seed 2027 --out results/order-study
```
