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
MESSAGE = "Dandelions :) ♥"
NUM_SEEDS = 26

FLUFF = [244, 248, 251, 254, 255, 231]
YELLOW = [136, 178, 214, 220, 226, 229]
GREENS = [22, 28, 28, 34, 35, 71, 77, 114]
EARTH = [52, 58, 94, 95, 130, 136]
SEED_COLORS = [248, 251, 254, 255, 231, 187]
GLINT_COLORS = [231, 229, 222]
MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
SHADE = ".:-=+*%@"
FLUFF_SHADE = ".:*+o"
RESET = "\033[0m"
PIVOT_Y = 0.27
SCENE_H = 1.5
ROOT_Y = -0.36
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


def add_puff(pts, c, R):
    """White seed head: radial filaments, each ending in a small feathery tuft."""
    n = 46
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - y * y)
        a = i * GOLDEN
        d = (r * math.cos(a), y, r * math.sin(a))
        u, v = basis(d)
        for j in range(3):
            p = mix(c, (d, R * (0.22 + 0.22 * j)))
            pts.append((*p, *d, FLUFF, -0.12, True, "F"))
        pts.append((*mix(c, (d, R * 0.96)), *d, FLUFF, 0.1, True, "F"))
        for k in range(5):
            b = k / 5 * 2 * math.pi + i
            p = mix(c, (d, R * 0.88), (u, math.cos(b) * R * 0.24), (v, math.sin(b) * R * 0.24))
            pts.append((*p, *d, FLUFF, 0.0, True, "F"))


def add_bloom(pts, c, axis, R, rnd):
    """Yellow flower head: a dense dome of thin florets."""
    u, v = basis(axis)
    for _ in range(90):
        cos_t = 1 - rnd.random() ** 0.8 * (1 - math.cos(1.45))
        sin_t = math.sqrt(1 - cos_t * cos_t)
        a = rnd.random() * 2 * math.pi
        d = norm(mix((0, 0, 0), (axis, cos_t), (u, math.cos(a) * sin_t), (v, math.sin(a) * sin_t)))
        for j in range(4):
            p = mix(c, (d, R * (0.35 + 0.65 * j / 3)))
            pts.append((*p, *d, YELLOW, 0.05, True, None))


def add_bracts(pts, base, axis, R, rnd):
    """Green reflexed bracts hanging under each head."""
    u, v = basis(axis)
    for i in range(12):
        a = i / 12 * 2 * math.pi + rnd.uniform(-0.1, 0.1)
        out = (u[0] * math.cos(a) + v[0] * math.sin(a),
               u[1] * math.cos(a) + v[1] * math.sin(a),
               u[2] * math.cos(a) + v[2] * math.sin(a))
        nrm = norm(mix((0, 0, 0), (out, 0.5), (axis, -1.0)))
        for j in range(5):
            t = j / 4
            p = mix(base, (out, R * (0.2 + 0.5 * t)), (axis, -R * (0.15 + 0.65 * t * t)))
            pts.append((*p, *nrm, GREENS, -0.05, True, None))


def build_scene():
    rnd = random.Random(21)
    pts = []
    root = (0.0, ROOT_Y, 0.0)

    kinds = ["puff", "bloom", "puff", "bloom", "puff", "bloom", "puff"]
    N = len(kinds)
    for i, kind in enumerate(kinds):
        f = i / (N - 1)
        az = i * GOLDEN
        rad = 0.04 + 0.42 * math.sqrt(f)
        c = (rad * math.cos(az), 0.74 - 0.30 * f + rnd.uniform(-0.02, 0.02), rad * math.sin(az))
        R = (0.16 if i == 0 else 0.14) if kind == "puff" else 0.11

        p1 = (c[0] * 0.15, ROOT_Y + 0.55 * (c[1] - ROOT_Y), c[2] * 0.15)
        axis = norm((c[0] - p1[0], c[1] - p1[1], c[2] - p1[2]))
        end = mix(c, (axis, -(0.85 * R if kind == "puff" else 0.1 * R)))
        horiz = math.hypot(c[0], c[2])
        out = (c[0] / horiz, 0.0, c[2] / horiz) if horiz > 1e-6 else (1.0, 0.0, 0.0)

        for j in range(64):
            p = bezier(root, p1, end, j / 63)
            pts.append((p[0], p[1], p[2], out[0], 0.0, out[2], GREENS, 0.25, True, None))

        if kind == "puff":
            add_bracts(pts, mix(c, (axis, -0.8 * R)), axis, R, rnd)
            add_puff(pts, c, R)
        else:
            add_bracts(pts, mix(c, (axis, -0.05 * R)), axis, R, rnd)
            add_bloom(pts, c, axis, R, rnd)

    for i in range(9):
        a = (i + 0.3) / 9 * 2 * math.pi + rnd.uniform(-0.15, 0.15)
        c_, s_ = math.cos(a), math.sin(a)
        Lr = rnd.uniform(0.32, 0.44)
        rise = rnd.uniform(0.10, 0.17)
        Wd = rnd.uniform(0.055, 0.075)
        teeth = rnd.choice([4, 5, 6])
        side = (-s_, 0.0, c_)
        for ti in range(32):
            t = ti / 31
            base = (c_ * Lr * t, ROOT_Y + 0.03 + rise * 4 * t * (1 - t), s_ * Lr * t)
            d = norm((c_ * Lr, rise * 4 * (1 - 2 * t), s_ * Lr))
            n = norm(cross(side, d))
            prof = math.sin(math.pi * t) ** 0.7 * (0.65 + 0.5 * t)
            W = Wd * prof * (1.0 - 0.55 * ((t * teeth) % 1.0))
            for wi in range(-4, 5):
                w = wi / 4
                curl = 0.02 * w * w
                p = (base[0] + side[0] * W * w * 1.0 + n[0] * curl,
                     base[1] + n[1] * curl,
                     base[2] + side[2] * W * w * 1.0 + n[2] * curl)
                rib = 0.25 if wi == 0 else 0.0
                pts.append((p[0], p[1], p[2], n[0], n[1], n[2], GREENS, rib, True, None))

    for i in range(12):
        a = rnd.random() * 2 * math.pi
        c_, s_ = math.cos(a), math.sin(a)
        r0 = rnd.uniform(0.0, 0.08)
        h = rnd.uniform(0.12, 0.22)
        lean = rnd.uniform(0.05, 0.14)
        for j in range(24):
            t = j / 23
            pts.append(((r0 + lean * t * t) * c_, ROOT_Y + h * t, (r0 + lean * t * t) * s_,
                        c_, 0.0, s_, GREENS, -0.1, True, None))

    for _ in range(260):
        r = 0.32 * math.sqrt(rnd.random())
        a = rnd.random() * 2 * math.pi
        pts.append((r * math.cos(a), ROOT_Y - 0.01 + 0.05 * (1 - r / 0.32), r * math.sin(a),
                    0.0, 1.0, 0.0, EARTH, rnd.uniform(-0.2, 0.2), False, None))

    floaters = []
    for _ in range(60):
        a = rnd.random() * 2 * math.pi
        el = rnd.uniform(-0.2, 1.3)
        rr = rnd.uniform(0.50, 0.66)
        floaters.append((rr * math.cos(a) * math.cos(el), 0.55 + rr * math.sin(el) * 0.8,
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
        if override == "F":
            ch = FLUFF_SHADE[int(b * len(FLUFF_SHADE))]
        else:
            ch = override or SHADE[int(b * len(SHADE))]
        plot(col, row, zt, ch, pal[int(b * len(pal))])

    for x, y, z, phase in floaters:
        col, row, zt = project(x, y + 0.025 * math.sin(t * 1.5 + phase), z)
        star = math.sin(t * 2 + phase) > 0.6
        plot(col, row, zt + 0.02, "*" if star else "·", 231 if star else 255)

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