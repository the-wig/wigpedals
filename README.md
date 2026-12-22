# Wigpedals

Wigpedals is my MATH 102 computational-modeling project. I use it to explore
how a recursive placement rule and a collision check build a growing pattern
of regular hexagons.

## The rule

A hexagon with side \(s\), center \(c\), and angle \(\theta\) has vertices

\[
v_k = c + s\bigl(\cos(\theta+k\pi/3),\sin(\theta+k\pi/3)\bigr).
\]

A child is anchored at the midpoint of a parent edge, on its outward normal.
Its side is \(s/\sqrt3\), so its area is one third of the parent's. The root
proposes children on all six edges. Later hexagons use zero-based edges 1
through 4.

A candidate is rejected when its intersection with an accepted hexagon has
area greater than
\[
10^{-10}\min(A_{\mathrm{candidate}},A_{\mathrm{accepted}}).
\]
This tolerance treats tiny floating-point slivers as contact. It is a
numerical rule, not exact non-overlap. Rejected candidates do not produce
children.

## What the math says

Without collision rejection, generation \(g\ge1\) would have
\(6\cdot4^{g-1}\) candidates. Since each hexagon's area shrinks by \(1/3\),
the unfiltered area at generation \(g\) is
\(2A_0(4/3)^{g-1}\). The actual accepted counts depend on collisions. The
program reports them rather than claiming a closed-form growth rate.

I don't claim this is a non-integer-dimensional fractal.

## Run it

```bash
uv sync --extra dev
uv run pytest
uv run wigpedals --depth 4 --out results/growth.png
```

For a small check of candidate-order sensitivity:

```bash
uv run python order_study.py --depth 4 --seed 2027 --out results/order-study
```
