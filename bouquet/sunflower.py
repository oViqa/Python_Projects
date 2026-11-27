import math
import os
import random
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.6
TILT = 0.30
CAM_DIST = 4.0
MESSAGE = "Sunflower ♥"
NUM_SEEDS = 26

PETAL = [130, 172, 178, 214, 220, 226]
DISC = [52, 52, 58, 94, 94, 130, 136]
RING = [94, 130, 136, 172, 178, 214]
GREENS = [22, 28, 28, 34, 35, 71, 77, 114]
EARTH = [52, 58, 94, 95, 130, 136]
SEED_COLORS = [178, 214, 220, 226, 229, 231]
GLINT_COLORS = [231, 229, 222]
MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
SHADE = ".:-=+*%@"
RESET = "\033[0m"
PIVOT_Y = 0.25
SCENE_H = 1.5
ROOT_Y = -0.38
GOLDEN = math.pi * (3 - math.sqrt(5))

_L = (-0.45, 0.6, 0.66)
_n = math.sqrt(sum(v * v for v in _L))
LX, LY, LZ = (v / _n for v in _L)


def norm(v):
    m = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def basis(axis):
    helper = (0.0, 1.0, 0.0) if abs(axis[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = norm(cross(helper, axis))
    return u, cross(axis, u)


def mix(p, *terms):
    x, y, z = p
    for d, k in terms:
        x += d[0] * k
        y += d[1] * k
        z += d[2] * k
    return (x, y, z)


def bezier(p0, p1, p2, t):
    a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
    return tuple(a * p0[i] + b * p1[i] + c * p2[i] for i in range(3))


def bezier_tangent(p0, p1, p2, t):
    return tuple(2 * (1 - t) * (p1[i] - p0[i]) + 2 * t * (p2[i] - p1[i]) for i in range(3))


def add_disc(pts, c, ax, u, v, Rd):
    """Seed disc: sunflower spiral (golden angle), slightly domed, gold ring at the rim."""
    N = 380
    for n in range(N):
        r = Rd * math.sqrt((n + 0.5) / N)
        a = n * GOLDEN
        o = (u[0] * math.cos(a) + v[0] * math.sin(a),
             u[1] * math.cos(a) + v[1] * math.sin(a),
             u[2] * math.cos(a) + v[2] * math.sin(a))
        k = r / Rd
        p = mix(c, (o, r), (ax, 0.015 + 0.03 * (1 - k * k)))
        nrm = norm(mix((0, 0, 0), (ax, 1.0), (o, 0.5 * k)))
        if k > 0.84:
            pts.append((*p, *nrm, RING, -0.12 + 0.1 * ((n % 3) - 1), True, "*+o"[n % 3]))
        else:
            pts.append((*p, *nrm, DISC, -0.38 + 0.12 * ((n % 3) - 1), True, "@%o"[n % 3]))


def add_back(pts, c, ax, u, v, Rd):
    """Green dome on the back of the head."""
    N = 240
    nrm = (-ax[0], -ax[1], -ax[2])
    for n in range(N):
        r = Rd * 0.98 * math.sqrt((n + 0.5) / N)
        a = n * GOLDEN
        o = (u[0] * math.cos(a) + v[0] * math.sin(a),
             u[1] * math.cos(a) + v[1] * math.sin(a),
             u[2] * math.cos(a) + v[2] * math.sin(a))
        k = r / Rd
        p = mix(c, (o, r), (ax, -0.035 - 0.05 * (1 - k * k)))
        pts.append((*p, *nrm, GREENS, 0.05, True, None))


def add_bracts(pts, c, ax, u, v, rnd):
    """Pointed green bracts around the back of the head."""
    nrm = (-ax[0], -ax[1], -ax[2])
    for layer, (count, phase, length) in enumerate([(18, 0.0, 0.25), (18, 0.5, 0.22)]):
        for i in range(count):
            a = (i + phase) / count * 2 * math.pi + rnd.uniform(-0.05, 0.05)
            out = (u[0] * math.cos(a) + v[0] * math.sin(a),
                   u[1] * math.cos(a) + v[1] * math.sin(a),
                   u[2] * math.cos(a) + v[2] * math.sin(a))
            side = cross(ax, out)
            for ti in range(7):
                t = ti / 6
                W = 0.045 * (1 - t) ** 0.7
                for wi in range(-2, 3):
                    w = wi / 2
                    p = mix(c, (out, 0.07 + length * t), (ax, -0.06 - 0.05 * layer - 0.07 * t * t),
                            (side, W * w))
                    rib = 0.2 if wi == 0 else 0.0
                    pts.append((*p, *nrm, GREENS, rib - 0.05 * layer, True, None))


def add_petals(pts, c, ax, u, v, Rd, rnd):
    """Two dense rings of yellow ray petals."""
    layers = [(21, 0.0, 0.18, 0.052, 0.0, 0.05), (21, 0.5, 0.15, 0.046, 0.012, 0.0)]
    for count, phase, Lp, hw, base_off, tone in layers:
        for i in range(count):
            a = (i + phase) / count * 2 * math.pi + rnd.uniform(-0.06, 0.06)
            out = (u[0] * math.cos(a) + v[0] * math.sin(a),
                   u[1] * math.cos(a) + v[1] * math.sin(a),
                   u[2] * math.cos(a) + v[2] * math.sin(a))
            side = cross(ax, out)
            L = Lp * rnd.uniform(0.9, 1.1)
            droop = rnd.uniform(0.2, 1.0)
            for ti in range(10):
                t = ti / 9
                r = Rd * 0.9 + L * t
                off = base_off + 0.025 * math.sin(math.pi * 0.8 * t) - droop * 0.07 * t * t
                W = hw * math.sin(math.pi * t ** 0.8) ** 0.7
                nrm = norm(mix((0, 0, 0), (ax, 1.0), (out, 0.45 * droop * t)))
                for wi in range(-2, 3):
                    w = wi / 2
                    p = mix(c, (out, r), (ax, off), (side, W * w))
                    vein = -0.12 if wi == 0 else 0.0
                    pts.append((*p, *nrm, PETAL, tone + vein + 0.08 * t, True, None))


def add_leaf(pts, base, a, Lb):
    """Heart-shaped leaf on a short petiole, drooping at the tip."""
    c_, s_ = math.cos(a), math.sin(a)
    side = (-s_, 0.0, c_)
    pet = 0.07
    for j in range(12):
        t = j / 11
        pts.append((base[0] + c_ * pet * t, base[1] + 0.015 * t, base[2] + s_ * pet * t,
                    c_, 0.0, s_, GREENS, 0.1, True, None))
    start = (base[0] + c_ * pet, base[1] + 0.015, base[2] + s_ * pet)
    Wm = Lb * 0.42
    for ti in range(30):
        t = ti / 29
        p0 = (start[0] + c_ * Lb * t, start[1] + 0.12 * t - 0.24 * t * t, start[2] + s_ * Lb * t)
        d = norm((c_ * Lb, 0.12 - 0.48 * t, s_ * Lb))
        n = norm(cross(side, d))
        W = Wm * 2.0 * t ** 0.5 * (1 - t) ** 0.8 * (0.92 + 0.08 * ((t * 7) % 1.0))
        for wi in range(-5, 6):
            w = wi / 5
            curl = -0.02 * w * w
            p = (p0[0] + side[0] * W * w + n[0] * curl,
                 p0[1] + n[1] * curl,
                 p0[2] + side[2] * W * w + n[2] * curl)
            rib = 0.25 if wi == 0 else 0.0
            pts.append((p[0], p[1], p[2], n[0], n[1], n[2], GREENS, rib, True, None))


def build_scene():
    rnd = random.Random(7)
    pts = []
    root = (0.0, ROOT_Y, 0.0)

    ax = norm((0.67, 0.74, 0.0))
    C = (0.09, 0.62, 0.0)
    u, v = basis(ax)
    Rd = 0.20

    E = mix(C, (ax, -0.07))
    P1 = mix(E, (ax, -0.38))
    stem = []
    for j in range(80):
        t = j / 79
        p = bezier(root, P1, E, t)
        stem.append(p)
        su, sv = basis(norm(bezier_tangent(root, P1, E, t)))
        rad = 0.028 - 0.010 * t
        for k in range(6):
            b = k / 6 * 2 * math.pi
            o = (su[0] * math.cos(b) + sv[0] * math.sin(b),
                 su[1] * math.cos(b) + sv[1] * math.sin(b),
                 su[2] * math.cos(b) + sv[2] * math.sin(b))
            q = mix(p, (o, rad))
            pts.append((*q, *o, GREENS, 0.1, True, None))

    for i, (t, Lb) in enumerate([(0.14, 0.34), (0.28, 0.30), (0.42, 0.26), (0.56, 0.20)]):
        add_leaf(pts, stem[int(t * 79)], 0.9 + i * 2.4, Lb)

    add_back(pts, C, ax, u, v, Rd)
    add_bracts(pts, C, ax, u, v, rnd)
    add_petals(pts, C, ax, u, v, Rd, rnd)
    add_disc(pts, C, ax, u, v, Rd)

    for i in range(10):
        a = rnd.random() * 2 * math.pi
        c_, s_ = math.cos(a), math.sin(a)
        r0 = rnd.uniform(0.04, 0.16)
        h = rnd.uniform(0.10, 0.20)
        lean = rnd.uniform(0.04, 0.12)
        for j in range(22):
            t = j / 21
            pts.append(((r0 + lean * t * t) * c_, ROOT_Y + h * t, (r0 + lean * t * t) * s_,
                        c_, 0.0, s_, GREENS, -0.05, True, None))

    for _ in range(260):
        r = 0.32 * math.sqrt(rnd.random())
        a = rnd.random() * 2 * math.pi
        pts.append((r * math.cos(a), ROOT_Y - 0.01 + 0.05 * (1 - r / 0.32), r * math.sin(a),
                    0.0, 1.0, 0.0, EARTH, rnd.uniform(-0.2, 0.2), False, None))

    floaters = []
    for _ in range(50):
        a = rnd.random() * 2 * math.pi
        el = rnd.uniform(-0.2, 1.3)
        rr = rnd.uniform(0.55, 0.68)
        floaters.append((rr * math.cos(a) * math.cos(el), 0.5 + rr * math.sin(el) * 0.8,
                         rr * math.sin(a) * math.cos(el), rnd.uniform(0, 6.28)))

    glints = []
    for _ in range(30):
        a = rnd.random() * 2 * math.pi
        rr = rnd.uniform(0.62, 0.78)
        glints.append((rr * math.cos(a), rnd.uniform(-0.3, 0.95), rr * math.sin(a),
                       rnd.uniform(0, 6.28), rnd.uniform(1.5, 4.0)))

    return pts, floaters, glints


def update_seeds(seeds, dt):
    while len(seeds) < NUM_SEEDS:
        seeds.append([random.random(), random.uniform(0.0, 1.2), random.uniform(0.04, 0.10),
                      random.uniform(0, 6.28), random.choice(SEED_COLORS), random.choice("*·'.")])
    for s in seeds:
        s[1] -= s[2] * dt
        if s[1] < 0:
            s[0], s[1], s[4], s[5] = random.random(), 1.0, random.choice(SEED_COLORS), random.choice("*·'.")


def render(scene, t, cols, rows, seeds):
    pts, floaters, glints = scene
    chars = [[" "] * cols for _ in range(rows)]
    colors = [[0] * cols for _ in range(rows)]
    zbuf = [[-1e9] * cols for _ in range(rows)]

    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 2) / SCENE_H, (cols - 2) / 3.0))
    sx_scale = scale * 2.0
    cx = cols / 2
    cy = view_rows / 2

    ang = t * SPIN_SPEED
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(TILT), math.sin(TILT)

    def project(x, y, z):
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yp = y - PIVOT_Y
        yt = yp * ct - zr * st
        zt = yp * st + zr * ct
        f = CAM_DIST / (CAM_DIST - zt)
        return int(cx + xr * f * sx_scale), int(cy - yt * f * scale), zt

    def plot(col, row, z, ch, color):
        if 0 <= row < view_rows and 0 <= col < cols and z > zbuf[row][col]:
            zbuf[row][col] = z
            chars[row][col] = ch
            colors[row][col] = color

    for x, y, phase, _, color, glyph in seeds:
        col = int((x + 0.03 * math.sin(t * 0.8 + phase)) * cols) % cols
        plot(col, int(y * view_rows), -50, glyph, color)

    for x, y, z, nx, ny, nz, pal, tone, two_sided, override in pts:
        col, row, zt = project(x, y, z)
        nxr = nx * ca - nz * sa
        nzr = nx * sa + nz * ca
        nyt = ny * ct - nzr * st
        nzt = ny * st + nzr * ct
        dot = nxr * LX + nyt * LY + nzt * LZ
        if two_sided and dot < 0:
            dot = -dot * 0.55
        b = 0.25 + 0.75 * max(0.0, dot) + tone
        b = min(0.999, max(0.0, b))
        ch = override or SHADE[int(b * len(SHADE))]
        plot(col, row, zt, ch, pal[int(b * len(pal))])

    for x, y, z, phase in floaters:
        col, row, zt = project(x, y + 0.025 * math.sin(t * 1.5 + phase), z)
        star = math.sin(t * 2 + phase) > 0.6
        plot(col, row, zt + 0.02, "*" if star else "·", 226 if star else 222)

    for x, y, z, phase, speed in glints:
        col, row, zt = project(x, y, z)
        tw = math.sin(t * speed + phase)
        if tw > 0.85:
            plot(col, row, zt, "*", GLINT_COLORS[0])
        elif tw > 0.4:
            plot(col, row, zt, "+", GLINT_COLORS[1])
        elif tw > 0.0:
            plot(col, row, zt, "·", GLINT_COLORS[2])

    mrow = rows - 2
    start = max(0, (cols - len(MESSAGE)) // 2)
    shift = int(t * 6)
    for i, ch in enumerate(MESSAGE):
        if start + i < cols:
            chars[mrow][start + i] = ch
            colors[mrow][start + i] = MSG_COLORS[(i + shift) % len(MSG_COLORS)]

    lines = []
    for r in range(rows):
        rc, rcol = chars[r], colors[r]
        last = -1
        parts = []
        for c in range(cols):
            ch = rc[c]
            if ch != " " and rcol[c] != last:
                last = rcol[c]
                parts.append(f"\033[38;5;{last}m")
            parts.append(ch)
        lines.append("".join(parts))
    return "\033[H" + "\n".join(lines) + RESET


def main():
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    scene = build_scene()
    seeds = []
    sys.stdout.write("\033[?25l\033[2J")
    start = last = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            dt, last = now - last, now
            size = shutil.get_terminal_size((80, 30))
            cols, rows = max(20, size.columns - 1), max(12, size.lines - 1)
            if (cols, rows) != last_size:
                sys.stdout.write("\033[2J")
                last_size = (cols, rows)
            update_seeds(seeds, dt)
            sys.stdout.write(render(scene, now - start, cols, rows, seeds))
            sys.stdout.flush()
            wait = 1 / FPS - (time.perf_counter() - now)
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET + "\033[?25h\033[2J\033[H")
        print("\033[38;5;220m♥\033[0m")


if __name__ == "__main__":
    main()