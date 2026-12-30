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

## Benchmarks

The runtime study and grid comparison are reproducible with the following commands:

```bash
uv run python runtime_study.py --max-depth 7 --repeats 5
uv run python benchmark.py --depths 1 2 3 4 5 6 7 8 9 --repeats 5
```

On the current machine, five runs per depth produced:

| Depth | Accepted hexagons | Median generation time |
|---:|---:|---:|
| 0 | 1 | 0.000125 s |
| 1 | 7 | 0.001344 s |
| 2 | 25 | 0.006778 s |
| 3 | 67 | 0.021459 s |
| 4 | 157 | 0.055758 s |
| 5 | 343 | 0.128544 s |
| 6 | 709 | 0.277047 s |
| 7 | 1,399 | 0.584449 s |

The spatial grid also produced the same geometry as the all-pairs reference
at every tested depth:

| Depth | Accepted hexagons | Grid median | All-pairs median | Speedup |
|---:|---:|---:|---:|---:|
| 1 | 7 | 0.001 s | 0.001 s | 0.8x |
| 2 | 25 | 0.004 s | 0.003 s | 0.9x |
| 3 | 67 | 0.011 s | 0.013 s | 1.2x |
| 4 | 157 | 0.030 s | 0.042 s | 1.4x |
| 5 | 343 | 0.071 s | 0.160 s | 2.3x |
| 6 | 709 | 0.191 s | 1.034 s | 5.4x |
| 7 | 1,399 | 0.561 s | 2.162 s | 3.9x |
| 8 | 2,677 | 0.952 s | 7.045 s | 7.4x |
| 9 | 4,999 | 1.417 s | 36.474 s | 25.7x |

These timings are machine-dependent measurements, not a formal complexity
bound.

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
