"""Places the balls on their disc and the discs on the map. Same input, same map: nothing is random."""
from __future__ import annotations

import math

DOT_GAP = 0.64   # distance between two test dots on a ring
DISC_GAP = 6.0   # free space kept between two discs
VIEW = (-0.26, 0.86, 0.7)             # where the page looks from, as a direction from the map's centre
FLAT = math.hypot(VIEW[0], VIEW[2])
LEAN = FLAT / VIEW[1]                 # how far one unit of height moves a disc up the screen, measured on the ground
SCREEN = 1100                         # width in pixels the map is expected to get, to size the names
LETTER, LINE = 8, 24                  # pixels one letter of a module's name and its line take


def ball(lines, tests):
    """Radius of the ball, (radius, angle) of each test dot around it, and the room both need."""
    r = 0.7 + math.sqrt(lines) * 0.072
    dots, ring, left = [], r + 0.6, tests
    while left > 0:
        n = min(left, int(2 * math.pi * ring / DOT_GAP))
        dots += [(round(ring, 2), round(2 * math.pi * j / n - math.pi / 2, 3)) for j in range(n)]
        left -= n
        ring += DOT_GAP
    return round(r, 2), dots, max(ring + 0.8, 3.8)


def pack(rooms):
    """Circles of the given radii as close to the centre as a spiral finds them. Returns (positions, disc radius)."""
    order = sorted(range(len(rooms)), key=lambda i: -rooms[i])
    placed, start = {}, 0.0
    for i in order:
        d, a = start, 0.0
        while any(math.hypot(d * math.cos(a) - x, d * math.sin(a) - y) < rooms[i] + rooms[j] for j, (x, y) in placed.items()):
            a += 0.35 if d < 1 else min(0.35, 0.6 / d)
            d += 0.011 if d < 8 else 0.004
        placed[i] = (d * math.cos(a), d * math.sin(a))
        start = max(0.0, d - 2 * rooms[i])
    cx, cy = sum(x for x, _ in placed.values()) / len(placed), sum(y for _, y in placed.values()) / len(placed)
    spots = [(placed[i][0] - cx, placed[i][1] - cy) for i in range(len(rooms))]
    return spots, max(math.hypot(x, y) + rooms[i] for i, (x, y) in enumerate(spots)) + 0.4


def ranks(ids, links):
    """0 for what nothing depends on, one more for each step down. A link that closes a cycle is left out."""
    out, state, rank = {i: [] for i in ids}, {}, {i: 0 for i in ids}
    for a, b in links:
        if a != b and b not in out[a]:
            out[a].append(b)
    order = []

    def visit(i):
        state[i] = "open"
        for j in list(out[i]):
            if state.get(j) == "open":
                out[i].remove(j)
            elif j not in state:
                visit(j)
        state[i] = "done"
        order.append(i)
    incoming = {i: sum(i in v for v in out.values()) for i in ids}
    for i in sorted(ids, key=lambda i: incoming[i]):
        if i not in state:
            visit(i)
    for i in reversed(order):
        for j in out[i]:
            rank[j] = max(rank[j], rank[i] + 1)
    for i in ids:  # what nothing depends on goes next to what it uses, not to the far end
        if not any(i in v for v in out.values()) and out[i]:
            rank[i] = min(rank[j] for j in out[i]) - 1
    return rank


def out_of(px, py, r, qx, qy):
    """The shortest push that takes a circle at p of radius r off the point q, or None when they are apart."""
    dx, dy = px - qx, py - qy
    d = math.hypot(dx, dy)
    if d >= r - 1e-6:
        return None
    return (dx / d * (r - d), dy / d * (r - d)) if d > 1e-6 else (0.0, r)


def pushes(a, b, ra, rb, rise, wide, tall):
    """Every push that disc b needs away from disc a. a and b are (right, down) on the ground, rise is how much
    further up the screen b's height lifts it, wide is the half width of a's and b's names, which are `tall` high."""
    yield out_of(b[0], b[1], ra + rb + DISC_GAP, a[0], a[1])
    bx, by = b[0], b[1] - rise
    yield out_of(bx, by, ra + rb + 1, a[0], a[1])
    for (cx, cy, r, w), (ox, oy, other), sign in (((a[0], a[1], ra, wide[0]), (bx, by, rb), 1), ((bx, by, rb, wide[1]), (a[0], a[1], ra), -1)):
        if w:  # the name sits on the far edge of its disc
            near = max(cx - w, min(cx + w, ox)), max(cy - r - tall, min(cy - r, oy))
            push = out_of(ox, oy, other + 1, *near)
            yield push and (push[0] * sign, push[1] * sign)
    if wide[0] and wide[1]:
        dx, dy = bx - a[0], (by - rb) - (a[1] - ra)
        right, down = wide[0] + wide[1] + 1 - abs(dx), tall - abs(dy)
        if right > 1e-6 and down > 1e-6:
            yield (0.0, math.copysign(down, dy)) if down < right else (math.copysign(right, dx), 0.0)


def separate(at, radius, height, wide, tall):
    """Push discs apart until no disc and no name covers another, on the ground and as seen from VIEW."""
    ids = list(at)
    while True:
        for _ in range(400):
            moved = False
            for n, i in enumerate(ids):
                for j in ids[n + 1:]:
                    for push in pushes(at[i], at[j], radius[i], radius[j], (height[j] - height[i]) * LEAN, (wide[i], wide[j]), tall):
                        if push:
                            for k, sign in ((i, -0.505), (j, 0.505)):
                                at[k][0] += push[0] * sign
                                at[k][1] += push[1] * sign
                            moved = True
                            break
            if not moved:
                return
        for i in ids:  # stuck: more room for everyone
            at[i] = [at[i][0] * 1.1, at[i][1] * 1.1]


def place(radius, links, names):
    """{id: (x, z, height)} for discs of the given radii; names holds the ones written above their disc.
    Seen from VIEW, depending modules are left and high, used ones right and low."""
    ids = list(radius)
    links = [(a, b) for a, b in links if a != b]
    rank = ranks(ids, links)
    deepest = max(rank.values()) or 1
    area = sum((radius[i] + DISC_GAP) ** 2 for i in ids)
    width, column = math.sqrt(area) * 2.2, {}
    at = {}
    for i in ids:
        column.setdefault(rank[i], []).append(i)
    for k, members in column.items():
        tall = sum(2 * radius[i] + DISC_GAP for i in members)
        y = -tall / 2
        for i in members:
            at[i] = [(k / deepest - 0.5) * width, y + radius[i] + DISC_GAP / 2]
            y += 2 * radius[i] + DISC_GAP
    home = {i: at[i][0] for i in ids}
    for step in range(300):
        cool = 1 - step / 300
        force = {i: [(home[i] - at[i][0]) * 0.05, -at[i][1] * 0.06] for i in ids}
        for a, b in links:
            dx, dy = at[b][0] - at[a][0], at[b][1] - at[a][1]
            d = math.hypot(dx, dy) or 1.0
            pull = (d - radius[a] - radius[b] - 2 * DISC_GAP) / d * 0.04
            for i, sign in ((a, 1), (b, -1)):
                force[i][0] += sign * dx * pull
                force[i][1] += sign * dy * pull
        for i in ids:
            at[i][0] += force[i][0] * cool
            at[i][1] += force[i][1] * cool
        for n, i in enumerate(ids):
            for j in ids[n + 1:]:
                dx, dy = at[j][0] - at[i][0], at[j][1] - at[i][1]
                d, need = math.hypot(dx, dy) or 1.0, radius[i] + radius[j] + DISC_GAP
                if d < need:
                    push = (need - d) / 2 * 0.6
                    at[i][0] -= dx / d * push
                    at[i][1] -= dy / d * push
                    at[j][0] += dx / d * push
                    at[j][1] += dy / d * push
    height = {i: 12 - 22 * rank[i] / deepest for i in ids}
    pixel = (max(at[i][0] + radius[i] for i in ids) - min(at[i][0] - radius[i] for i in ids)) / SCREEN
    separate(at, radius, height, {i: len(names.get(i, "")) * LETTER * pixel / 2 for i in ids}, LINE * pixel * math.hypot(*VIEW) / VIEW[1])
    left, right = min(at[i][0] - radius[i] for i in ids), max(at[i][0] + radius[i] for i in ids)
    top, bottom = min(at[i][1] - radius[i] for i in ids), max(at[i][1] + radius[i] for i in ids)
    spots, cos, sin = {}, VIEW[2] / FLAT, VIEW[0] / FLAT
    for i in ids:  # right and down as seen from VIEW, turned into x and z
        u, v = at[i][0] - (left + right) / 2, at[i][1] - (top + bottom) / 2
        spots[i] = round(u * cos + v * sin, 2), round(v * cos - u * sin, 2), round(height[i], 2)
    return spots
