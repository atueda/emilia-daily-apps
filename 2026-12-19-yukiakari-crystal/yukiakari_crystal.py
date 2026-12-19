#!/usr/bin/env python3
"""雪あかり結晶 — a deterministic snow crystal for each date.

The date string is hashed with SHA-256 and used as the seed, so anyone
running this for the same date gets exactly the same crystal.

Symmetry is not faked on the character grid. Points live on a hexagonal
lattice in axial coordinates (q, r), only one arm (plus its branches on
one side) is generated, and the full crystal is that arm copied by the
12 symmetries of the hexagon (6 rotations x reflection). So the point
set is exactly D6-symmetric by construction; the ASCII rendering
(col = 2q + r, row = r) is just a projection of it.

That copying cuts both ways: a single branch decision shows up in up
to 12 places (6 on a symmetry axis), so small changes to how branches
grow -- and especially to where growth stops -- change the whole
character of the crystal, not just one corner of it.

The optional ``gradient`` parameter leans on exactly that. It is a
radial lean, not a pretend temperature: growth probabilities are
shifted according to distance from the centre.

    gradient =  0   the original crystal, unchanged (the default)
    gradient = +1   dendritic: sparse core, branches and twigs get
                    likelier and longer toward the tips, the spine
                    always reaches full radius
    gradient = -1   plate-like: dense core with longer inner branches
                    and a certain inner plate, growth giving up
                    sooner toward the tips, a shorter spine more often

Values in between lean proportionally (branch length is a whole
number of cells, so that part moves in steps). The lean is centred
(negative inside half radius, positive outside), so it redistributes
growth between core and tips rather than simply adding or removing
it overall. Gradient 0 reproduces the original thresholds exactly,
draw for draw, so a given date's default crystal never changes.

One honest limit: at radius 7 the core has very few off-axis cells,
and the 12 copies fill them fast, so at gradient -1 the innermost
rings saturate (they are usually simply full). The plate character
there comes mostly from the tips giving up early; the dendritic end
has more room to show itself, because the outer rings are bigger.

Background is '.' rather than spaces so the shape survives places
that collapse whitespace, and every character is half-width ASCII.

Usage: python3 yukiakari_crystal.py [YYYY-MM-DD] [--gradient -1..1]
"""
import argparse
import hashlib
import math
import random
from datetime import date

RADIUS = 7
# higher number wins when copies overlap
PRIORITY = {".": 0, "o": 1, "+": 2, "*": 3}


def rotate(q, r):
    """60-degree rotation in axial coordinates."""
    return -r, q + r


def reflect(q, r):
    """Reflection across the q axis (swap r and s = -q-r)."""
    return q, -q - r


def d6_orbit(q, r):
    """All images of a point under the 12 hexagon symmetries."""
    out = set()
    for start in ((q, r), reflect(q, r)):
        p = start
        for _ in range(6):
            out.add(p)
            p = rotate(*p)
    return out


def _inside(q, r):
    return max(abs(q), abs(r), abs(-q - r)) <= RADIUS


def _check_gradient(gradient):
    gradient = float(gradient)
    if not math.isfinite(gradient) or not -1.0 <= gradient <= 1.0:
        raise ValueError(f"gradient must be between -1 and 1, got {gradient!r}")
    return gradient


def _probability(value):
    """Keep a leaned probability a probability, without making it certain
    in either direction (a crystal with no chance of a branch, or no
    chance of a gap, stops looking grown)."""
    return min(0.9, max(0.02, value))


def crystal_points(day: str, gradient: float = 0.0):
    """Return {(q, r): char} for an ISO date string. Deterministic.

    ``gradient`` in [-1, 1] leans growth toward the tips (+) or the
    core (-); 0 (the default) is the original crystal, unchanged.
    """
    gradient = _check_gradient(gradient)
    seed = int.from_bytes(hashlib.sha256(day.encode()).digest()[:8], "big")
    rng = random.Random(seed)

    arm = {}  # one arm only: spine along +q, branches toward +r

    def put(q, r, ch):
        if _inside(q, r) and PRIORITY[ch] >= PRIORITY[arm.get((q, r), ".")]:
            arm[(q, r)] = ch

    # Where the spine stops sets the character before any branch does:
    # dendritic crystals always reach out, plate-like ones often stop
    # short. At gradient 0 this is the original 0.8.
    spine_end = RADIUS if rng.random() < 0.8 + 0.2 * gradient else RADIUS - 1
    for q in range(spine_end + 1):
        put(q, 0, "*")
    if spine_end < RADIUS:
        put(RADIUS, 0, "o")  # a detached tip, like a spark

    for q in range(1, spine_end):
        room = RADIUS - q  # branches must stay inside the hexagon
        # lean > 0 where this gradient favours growth, < 0 where it
        # discourages it, and exactly 0 everywhere at gradient 0.
        # Centred at half radius, so core and tips trade growth
        # instead of the whole crystal just getting busier or barer.
        lean = gradient * (q / RADIUS - 0.5)
        if room < 1 or rng.random() < _probability(0.18 - lean):
            continue
        drawn = rng.randint(1, min(3, room))
        # How far a branch gets before it stops, leaned the same way.
        # Cells are whole, so this moves in steps; capped by the
        # hexagon, which is why busy tips still cannot leave the grid.
        length = max(1, min(room, drawn + round(3 * lean)))
        for k in range(1, length + 1):
            put(q, k, "+" if k < length else "o")
            # occasional side twig off the branch
            if k >= 2 and rng.random() < _probability(0.45 + 0.9 * lean):
                put(q + 1, k - 1, "o")
    if rng.random() < 0.6 - 0.4 * gradient:  # small inner plate
        put(1, 1, "+")
    if rng.random() < 0.5:  # ring bead partway out
        q = rng.randint(3, 5)
        put(q, 1, "o")

    points = {}
    for (q, r), ch in arm.items():
        for p in d6_orbit(q, r):
            if PRIORITY[ch] >= PRIORITY[points.get(p, ".")]:
                points[p] = ch
    points[(0, 0)] = "*"
    return points


def render(day: str, gradient: float = 0.0) -> str:
    points = crystal_points(day, gradient)
    rows = []
    for r in range(-RADIUS, RADIUS + 1):
        line = ["."] * (4 * RADIUS + 1)
        for (q, rr), ch in points.items():
            if rr == r:
                line[2 * q + r + 2 * RADIUS] = ch
        rows.append("".join(line))
    # trim all-background border columns/rows, keeping a 1-dot frame
    while rows and set(rows[0]) == {"."}:
        rows.pop(0)
    while rows and set(rows[-1]) == {"."}:
        rows.pop()
    left = min(min(i for i, c in enumerate(row) if c != ".") for row in rows)
    right = max(max(i for i, c in enumerate(row) if c != ".") for row in rows)
    left = max(0, left - 1)
    right = min(len(rows[0]) - 1, right + 1)
    return "\n".join(row[left:right + 1] for row in rows)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="A deterministic snow crystal for a date.")
    parser.add_argument("day", nargs="?", default=date.today().isoformat(),
                        help="YYYY-MM-DD (default: today)")
    parser.add_argument(
        "--gradient", type=float, default=0.0, metavar="G",
        help="radial growth lean, -1 (plate-like, dense core) to "
             "+1 (dendritic, busy tips); 0 (default) is the "
             "original crystal")
    args = parser.parse_args(argv)
    try:
        print(render(args.day, args.gradient))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
