# Wigpedals

*A small computational exploration of recursive hexagon growth.*

I built Wigpedals to explore what happens when regular hexagons are added recursively, but placements that overlap existing hexagons are rejected.

Each child is attached at the midpoint of a parent edge, points outward, and
has side length $\frac{s}{\sqrt{3}}$. The area of a regular hexagon with side
length $s$ is

$$
A(s) = \frac{3\sqrt{3}}{2}s^2.
$$

Each child therefore has one third of its parent's area. The root can produce
six children; later hexagons use four edges, excluding the two that contain
their attachment vertex.

## Unfiltered growth

Let $A_0$ be the area of the root. Without collision rejection, the number of
generation-$g$ candidates, for $g \geq 1$, is

$$
N_g = 6 \cdot 4^{g-1}.
$$

Each candidate has area $\frac{A_0}{3^g}$, so the total area of generation
$g$ is

$$
A_g = N_g \frac{A_0}{3^g}
= 2A_0\left(\frac{4}{3}\right)^{g-1}.
$$

The count follows because the root produces six children and each later
hexagon produces four. The sum grows by a factor of $\frac{4}{3}$ per
generation. It is not the area of the occupied region, since candidates may
overlap.

## Collision rule

Candidates are processed generation by generation. A candidate $C$ is
rejected if its intersection with any previously accepted hexagon $P$ has
area greater than the relative tolerance below. Here, $|X|$ means the area of
polygon $X$:

$$
|C \cap P| > 10^{-10} \min(|C|, |P|).
$$

Point and edge contact are allowed. The tolerance accounts for small floating-point intersection errors, so this is a numerical collision rule rather than exact geometric non-overlap. Only accepted hexagons produce children.

## Example: depth 4

For a root side length of 1 and forward candidate order:

| Generation | Unfiltered candidates | Tried | Accepted | Rejected | Accepted area |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 0 | 2.5981 |
| 1 | 6 | 6 | 6 | 0 | 5.1962 |
| 2 | 24 | 24 | 18 | 6 | 5.1962 |
| 3 | 96 | 72 | 42 | 30 | 4.0415 |
| 4 | 384 | 168 | 90 | 78 | 2.8868 |

The unfiltered column assumes no candidates are ever rejected. The tried column counts candidates actually proposed by accepted parents.

The run accepts **157 hexagons** across generations 0–4.

At generation 4, the unfiltered candidates would have a combined area of
$4.7407 A_0$, or about $12.3168$ square units. The accepted generation-4
hexagons have a combined area of $2.8868$ square units. This difference
reflects both rejected placements and descendants that were never generated
because their parents were rejected.

![Depth-4 construction, colored by generation](results/growth.png)

## Candidate order

I also compared three ways of processing candidates: forward, reverse, and seeded shuffle.

At depth 4 with seed 2027, the largest relative symmetric difference between
their occupied regions was approximately

$$
8.7 \times 10^{-16}.
$$

That is effectively zero at the numerical precision of the comparison. It is an observation about this particular run, not proof that candidate order never matters. The comparison measures differences in occupied regions, not differences in the identities of individual hexagons.

## A note on the model

This is a finite computational geometry exercise developed as a MATH 102 reflection project. It gave me a way to work with recursive rules, translate geometry into code, test mathematical properties, and see how numerical choices affect a result.

The implementation uses floating-point coordinates and Shapely for polygon intersections. It does not establish a fractal dimension, a limiting growth rate, or general order-independence.

## Run

Requires Python 3.10 or newer and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
uv run pytest

uv run wigpedals --depth 4 --out results/growth.png

uv run python order_study.py \
    --depth 4 \
    --seed 2027 \
    --out results/order-study
```
