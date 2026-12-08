import numpy as np
import os
import random
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.55
TILT = 0.12
CAM_DIST = 4.0
MESSAGE = 'Spider Lily ♥'
NUM_EMBERS = 30
DITHER = 0.75          # 0 = solid fill, higher = more stippled shading

# 256-colour palettes (dark -> bright)
PETAL = [52, 88, 88, 124, 124, 160, 160, 196, 196, 196]
FILAMENT = [52, 88, 124, 160, 160, 196]
ANTHER = [136, 172, 178, 214, 220, 221]
GREENS = [22, 28, 34, 64, 70, 71, 107]
BRACT = [52, 58, 94, 95, 101, 137]
EMBER_COLORS = [52, 88, 124, 160, 196, 196]
GLINT_COLORS = [203, 197, 160]
MSG_COLORS = [88, 124, 160, 196, 196, 197, 196, 196, 160, 124]
RESET = '\033[0m'

PIVOT_Y = 0.10
SCENE_H = 1.78
SCENE_W = 2.35
ROOT_Y = -0.75
HEAD_Y = 0.30
UP = np.array((0., 1., 0.))

# braille: each character is a 2x4 grid of dots
BRAILLE_BITS = np.array([[0x01, 0x08], [0x02, 0x10], [0x04, 0x20], [0x40, 0x80]])
# 4x4 ordered-dither matrix: dot density follows the lighting
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5)/16


def norm(v):
    v = np.asarray(v, dtype=float)
    return v / (np.linalg.norm(v) or 1.0)


LIGHT = norm((-0.45, 0.6, 0.66))


def basis(axis):
    helper = (0., 1., 0.) if abs(axis[1]) < 0.9 else (1., 0., 0.)
    u = norm(np.cross(helper, axis))
    return u, np.cross(axis, u)


def bezier(p0, p1, p2, t):
    return (1-t)**2*p0 + 2*(1-t)*t*p1 + t*t*p2


def bezier_tangent(p0, p1, p2, t):
    return 2*(1-t)*(p1-p0) + 2*t*(p2-p1)


class Cloud:
    """Collects points: position, normal, palette, tone."""
    def __init__(self):
        self.pos, self.nrm, self.pal, self.tone = [], [], [], []

    def add(self, p, n, pal, tone):
        self.pos.append(p)
        self.nrm.append(n)
        self.pal.append(pal)
        self.tone.append(tone)


def add_petal(cl, F, ax, out, rnd, s):
    """Narrow wavy petal that shoots out and curls back on itself."""
    side = np.cross(ax, out)
    steps = max(24, int(66*s))
    L = .27*s*rnd.uniform(.85, 1.1)
    ds = L/steps
    curl = rnd.uniform(2.4, 3.0)
    phase = rnd.uniform(0, 6.28)
    twist = rnd.uniform(-.6, .6)
    p = F + out*.008*s
    nw = 5 if s > .7 else 3
    for ti in range(steps):
        t = ti/(steps-1)
        th = .5 + curl*t**1.3                       # angle away from floret axis
        d = np.cos(th)*ax + np.sin(th)*out
        sd = norm(side*np.cos(twist*t) + np.cross(d, side)*np.sin(twist*t))
        n = norm(np.cross(d, sd))
        W = .032*s*min(1., t*5+.2)*(1-.55*t)
        ruffle = .012*s*np.sin(t*13+phase) + .004*s*np.sin(t*31+phase*2)
        for wi in range(-nw, nw+1):
            w = wi/nw
            edge = abs(wi) == nw
            tone = .28 if edge else (.16 if wi == 0 else -.1 + .05*abs(w))
            cl.add(p + sd*W*w + n*ruffle*w*w, n, PETAL, tone - .12*(1-t))
        p = p + d*ds


def add_stamen(cl, F, ax, out, rnd, length, s):
    """Long whisker arcing out and up, its tip hooking over, with an anther."""
    steps = max(30, int(110*s))
    ds = length*s/steps
    bend = rnd.uniform(.5, 1.0)
    hook = rnd.uniform(1.2, 2.2) * rnd.choice((1, 1, -1))
    p = F.copy()
    side = np.cross(ax, out)
    for ti in range(steps):
        t = ti/(steps-1)
        th = .25 + bend*t*t
        d = norm(np.cos(th)*ax + np.sin(th)*out + UP*(1.3*t**2.5))
        if t > .8:                                   # the little hook at the end
            k = (t-.8)/.2
            d = norm(d*np.cos(hook*k) + np.cross(side, d)*np.sin(hook*k))
        cl.add(p, norm(out + UP*.3), FILAMENT, .15+.2*t)
        p = p + d*ds
    # anther: a little golden bar sitting crosswise on the filament tip
    bar = norm(np.cross(d, UP) + side*.3)
    big = s > .7
    m = 7 if big else 3
    for k in range(m):
        q = p + bar*(.018 if big else .012)*s*(k/(m-1)-.5)
        cl.add(q, UP, ANTHER, .35)
        if big:
            cl.add(q + d*.004*s, UP, ANTHER, .25)


def add_floret(cl, F, ax, rnd, s):
    u, v = basis(ax)
    rot = rnd.uniform(0, 6.28)
    for i in range(6):
        a = rot + i/6*2*np.pi + rnd.uniform(-.12, .12)
        add_petal(cl, F, ax, u*np.cos(a)+v*np.sin(a), rnd, s)
    for i in range(6):
        a = rot + (i+.5)/6*2*np.pi + rnd.uniform(-.2, .2)
        add_stamen(cl, F, ax, u*np.cos(a)+v*np.sin(a), rnd, rnd.uniform(.40, .54), s)
    add_stamen(cl, F, ax, u*np.cos(rot+1.)+v*np.sin(rot+1.), rnd, .58, s)   # pistil


def add_lily(cl, base, head, s, rnd, florets):
    mid = (base+head)/2 + np.array((rnd.uniform(-.04, .04), 0., rnd.uniform(-.04, .04)))
    # tall, thin, leafless stem
    n = int(420*s)
    for j in range(n):
        t = j/(n-1)
        p = bezier(base, mid, head, t)
        su, sv = basis(norm(bezier_tangent(base, mid, head, t)))
        rad = (.014-.004*t)*max(s, .75)
        for k in range(10):
            b = k/10*2*np.pi
            o = su*np.cos(b)+sv*np.sin(b)
            cl.add(p+o*rad, o, GREENS, .05)
    # two papery bracts hanging under the flower head
    tang = norm(bezier_tangent(base, mid, head, 1.))
    bu, bv = basis(tang)
    for k in range(2):
        a = rnd.uniform(0, 6.28) + k*np.pi
        o = bu*np.cos(a)+bv*np.sin(a)
        bside = np.cross(tang, o)
        for ti in range(30):
            t = ti/29
            c = head - tang*.09*s*t + o*(.012+.03*t*t)*s
            Wb = .012*s*np.sin(np.pi*min(1., t*1.1+.05))
            for wi in range(-2, 3):
                cl.add(c + bside*Wb*wi/2, o, BRACT, .2 if abs(wi) == 2 else 0.)
    # umbel of florets radiating from the stem top
    off = rnd.uniform(0, 6.28)
    for k in range(florets):
        az = off + k/florets*2*np.pi + rnd.uniform(-.25, .25)
        el = rnd.uniform(-.25, .85)
        d = np.array((np.cos(az)*np.cos(el), np.sin(el), np.sin(az)*np.cos(el)))
        plen = .07*s*rnd.uniform(.8, 1.2)
        for j in range(24):
            cl.add(head + d*plen*j/23, d, GREENS, .1)
        add_floret(cl, head + d*plen, norm(d + UP*.2), rnd, s)


def build_scene():
    rnd = random.Random(5)
    cl = Cloud()
    # the big one in the middle
    add_lily(cl, np.array((0., ROOT_Y, 0.)), np.array((0., HEAD_Y, 0.)), 1.0, rnd, 9)
    # smaller ones around it, all growing from the same patch
    for ang, r, hy, s in [(.3, .55, -.12, .50), (1.9, .50, -.30, .42),
                          (3.3, .58, -.05, .55), (4.8, .52, -.24, .45)]:
        b = np.array((r*np.cos(ang), ROOT_Y, r*np.sin(ang)))
        add_lily(cl, b, np.array((b[0], hy, b[2])), s, rnd, 7)

    positions = np.array(cl.pos, dtype=float)
    normals = np.array(cl.nrm, dtype=float)
    tones = np.array(cl.tone, dtype=float)
    lengths = np.array([len(p) for p in cl.pal])
    palettes = np.zeros((len(cl.pal), lengths.max()), dtype=int)
    for i, p in enumerate(cl.pal):
        palettes[i, :lengths[i]] = p

    glints = []
    for _ in range(26):
        a = rnd.random()*2*np.pi
        rr = rnd.uniform(.85, 1.05)
        glints.append((rr*np.cos(a), rnd.uniform(-.5, .9), rr*np.sin(a),
                       rnd.uniform(0, 6.28), rnd.uniform(1.5, 4.)))
    geom = (positions, normals, tones, lengths, palettes)
    return geom, np.array(glints)


def update_embers(embers, dt):
    while len(embers) < NUM_EMBERS:
        embers.append([random.random(), random.uniform(0., 1.), random.uniform(.03, .08),
                       random.uniform(0, 6.28), random.choice(EMBER_COLORS), random.choice("·.'*")])
    for e in embers:
        e[1] += e[2]*dt
        if e[1] > 1:
            e[0], e[1] = random.random(), 0.
            e[4], e[5] = random.choice(EMBER_COLORS), random.choice("·.'*")


def render(scene, t, cols, rows, embers):
    geom, glints = scene
    positions, normals, tones, lengths, palettes = geom
    view_rows = rows-2
    W, H = cols*2, view_rows*4                      # braille dot resolution
    scale = max(4., min((H-4)/SCENE_H, (W-4)/SCENE_W))
    cx, cy = W/2, H/2
    ang = t*SPIN_SPEED
    ca, sa = np.cos(ang), np.sin(ang)
    ct, st = np.cos(TILT), np.sin(TILT)
    Ry = np.array([[ca, 0, -sa], [0, 1, 0], [sa, 0, ca]])
    Rx = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
    R = Rx @ Ry

    def project(points):
        tr = (np.asarray(points)-np.array([0, PIVOT_Y, 0])) @ R.T
        xr, yt, zt = tr.T
        f = CAM_DIST/(CAM_DIST-zt)
        return cx+xr*f*scale, cy-yt*f*scale, zt

    # light every point, then thin out the shadows (stippled look)
    x, y, z = project(positions)
    dot = (normals @ R.T) @ LIGHT
    dot = np.where(dot < 0, -dot*.6, dot)
    b = np.clip(.22+.78*dot+tones, 0., .999)
    col_idx = palettes[np.arange(len(b)), (b*lengths).astype(int)]
    X, Y = x.astype(int), y.astype(int)
    ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
    X, Y, Z, C, B = X[ok], Y[ok], z[ok], col_idx[ok], b[ok]

    # z-buffer per dot: nearest point wins
    order = np.argsort(-Z, kind='stable')
    _, first = np.unique((Y*W+X)[order], return_index=True)
    win = order[first]
    X, Y, Z, C, B = X[win], Y[win], Z[win], C[win], B[win]

    # ordered dithering: bright surfaces solid, shadows stippled
    keep = B > BAYER[Y % 4, X % 4]*DITHER
    X, Y, Z, C = X[keep], Y[keep], Z[keep], C[keep]

    # pack dots into braille characters; colour = nearest dot in the cell
    cell = (Y//4)*cols + X//2
    bits = np.zeros(view_rows*cols, dtype=int)
    np.bitwise_or.at(bits, cell, BRAILLE_BITS[Y % 4, X % 2])
    cell_color = np.zeros(view_rows*cols, dtype=int)
    order = np.argsort(-Z, kind='stable')
    cells_u, first = np.unique(cell[order], return_index=True)
    cell_color[cells_u] = C[order[first]]

    chars = np.full((rows, cols), ' ', dtype='<U1')
    colors = np.zeros((rows, cols), dtype=int)
    filled = bits > 0
    flat_chars = chars[:view_rows].reshape(-1)
    flat_chars[filled] = [chr(0x2800 + v) for v in bits[filled]]
    chars[:view_rows] = flat_chars.reshape(view_rows, cols)
    colors[:view_rows] = cell_color.reshape(view_rows, cols)

    def put(c, r, ch, color):
        if 0 <= r < view_rows and 0 <= c < cols and chars[r, c] == ' ':
            chars[r, c] = ch
            colors[r, c] = color

    # twinkling glints around the flower (only in empty cells)
    gx, gy, _ = project(glints[:, :3])
    tw = np.sin(t*glints[:, 4]+glints[:, 3])
    for c, r, w in zip((gx/2).astype(int), (gy/4).astype(int), tw):
        if w > .85:
            put(c, r, '*', GLINT_COLORS[0])
        elif w > .4:
            put(c, r, '+', GLINT_COLORS[1])
        elif w > 0:
            put(c, r, '·', GLINT_COLORS[2])

    # embers drifting up in the background
    for ex, ey, _, ph, color, glyph in embers:
        put(int(((ex+.03*np.sin(t*.9+ph)) % 1.)*cols), int((1-ey)*view_rows), glyph, color)

    mrow = rows-2
    start = max(0, (cols-len(MESSAGE))//2)
    shift = int(t*6)
    for i, ch in enumerate(MESSAGE):
        if start+i < cols:
            chars[mrow, start+i] = ch
            colors[mrow, start+i] = MSG_COLORS[(i+shift) % len(MSG_COLORS)]

    lines = []
    for rc, rcol in zip(chars, colors):
        last = -1
        parts = []
        for ch, color in zip(rc, rcol):
            if ch != ' ' and color != last:
                last = color
                parts.append(f'\033[38;5;{last}m')
            parts.append(ch)
        lines.append(''.join(parts))
    return '\033[H'+'\n'.join(lines)+RESET


def main():
    if os.name == 'nt':
        os.system('')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    scene = build_scene()
    embers = []
    sys.stdout.write('\033[?25l\033[2J')
    start = last = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            dt, last = now-last, now
            size = shutil.get_terminal_size((80, 30))
            cols, rows = max(20, size.columns-1), max(12, size.lines-1)
            if (cols, rows) != last_size:
                sys.stdout.write('\033[2J')
                last_size = (cols, rows)
            update_embers(embers, dt)
            sys.stdout.write(render(scene, now-start, cols, rows, embers))
            sys.stdout.flush()
            wait = 1/FPS-(time.perf_counter()-now)
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET+'\033[?25h\033[2J\033[H')
        print('\033[38;5;196m♥\033[0m')


if __name__ == '__main__':
    main()
