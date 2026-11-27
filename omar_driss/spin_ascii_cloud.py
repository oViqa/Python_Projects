"""
STYLE 2 - "Living relief" (3D point cloud + z-buffer, like the Christmas-tree script)

Every character of your art becomes a particle in 3D.  Darker / more saturated
characters pop forward, the whole thing is domed into a soft thick body, and a
dim back layer fills the far side, so it looks like a real object while it does
full 360-degree turns.  Particles ripple like petals in the wind, a few sparkle,
and the turn speed breathes, so the motion never feels mechanical.

Usage:  python spin_ascii_cloud.py [image-ascii.html | art.txt] [--256 | --truecolor]
"""
import html as htmllib
import math
import os
import random
import re
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.55       # radians / second
BREATH = 0.45           # how much the spin speed breathes (0 = constant)
TILT = 0.16
CAM_DIST = 4.0
RELIEF = 0.16           # how far dark/colorful parts pop forward
DOME = 0.20             # extra bulge in the middle -> a thick body
THICK = 0.10            # gap between the front layer and the dim back layer
BACK_FRAC = 0.55        # how dense the back layer is (0..1)
RIPPLE = 0.022          # petal-like fluttering amplitude
SPARKLES = 0.025        # fraction of particles that twinkle
MAX_OVERSAMPLE = 4.0    # particles kept per terminal cell (speed vs. quality)
BOOST = 1.12
GAMMA = 0.85
MESSAGE = "driss o omar"
ART_FILE = "image-ascii.html"

MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
RESET = "\033[0m"
PLAIN_LUM = {"@": 1.0, "#": .9, "S": .8, "%": .7, "?": .62, "*": .54,
             "+": .46, ";": .38, ":": .30, ",": .22, ".": .15}


# ------------------------------------------------------------------ loading
def load_art(path):
    """-> rows of (char, (r, g, b)); handles the colored .html or plain text."""
    here = os.path.dirname(os.path.abspath(__file__))
    if not os.path.exists(path) and os.path.exists(os.path.join(here, path)):
        path = os.path.join(here, path)
    with open(path, encoding="utf-8") as f:
        src = f.read()
    rows = [[]]
    if "<pre" in src:
        pre = src[src.index("<pre") :]
        pre = pre[pre.index(">") + 1 : pre.rindex("</pre>")]
        pat = r'<span style="color:#([0-9a-fA-F]{6})">(.*?)</span>|(\n)'
        for m in re.finditer(pat, pre, re.S):
            if m.group(3):
                rows.append([])
                continue
            h = m.group(1)
            rgb = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
            for ch in htmllib.unescape(m.group(2)):
                rows[-1].append((ch, rgb))
    else:
        for line in src.splitlines():
            rows.append([(ch, (int(255 * PLAIN_LUM.get(ch, .5)),) * 3) for ch in line])
    rows = [r for r in rows if r]
    if not rows:
        raise ValueError("no art found in " + path)
    w = max(len(r) for r in rows)
    pad = (" ", (255, 255, 255))
    return [r + [pad] * (w - len(r)) for r in rows]


def cut_out_background(rows):
    """Flood-fill the near-white background from the border -> None (transparent)."""
    H, W = len(rows), len(rows[0])

    def white(c):
        ch, (r, g, b) = c
        return ch == " " or (r + g + b) / 3 > 232

    bg = [[False] * W for _ in range(H)]
    stack = [(y, x) for y in range(H) for x in (0, W - 1)] + \
            [(y, x) for x in range(W) for y in (0, H - 1)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < H and 0 <= x < W and not bg[y][x] and white(rows[y][x]):
            bg[y][x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    out = []
    for y in range(H):
        out.append([None if bg[y][x] else rows[y][x] for x in range(W)])
    return out


def lift(rgb):
    return tuple(min(255, int(255 * ((c / 255) ** GAMMA) * BOOST)) for c in rgb)


# ------------------------------------------------------------------ colour
def to256(r, g, b):
    if abs(r - g) < 10 and abs(g - b) < 10:
        if r < 4:
            return 16
        if r > 246:
            return 231
        return 232 + max(0, min(23, round((r - 8) / 10)))
    q = lambda v: round(v / 255 * 5)
    return 16 + 36 * q(r) + 6 * q(g) + q(b)


def make_sgr(truecolor):
    cache = {}

    def sgr(tid, rgb, lvl):
        key = tid * 64 + lvl
        s = cache.get(key)
        if s is None:
            m = lvl / 10.0
            r, g, b = (min(255, int(c * m)) for c in rgb)
            s = f"\033[38;2;{r};{g};{b}m" if truecolor else f"\033[38;5;{to256(r, g, b)}m"
            cache[key] = s
        return s

    return sgr


# ------------------------------------------------------------------ scene
class Scene:
    pass


def build_scene(path, truecolor):
    rows = cut_out_background(load_art(path))
    H, W = len(rows), len(rows[0])
    CH, CW = 1.0, W / (2.0 * H)
    rnd = random.Random(11)
    sc = Scene()
    sc.sgr = make_sgr(truecolor)
    sc.texels = []
    pts = []          # x, y, z, texel id, phase, back?, sparkle?
    for j in range(H):
        y = (0.5 - (j + 0.5) / H) * CH
        for i in range(W):
            c = rows[j][i]
            if c is None or c[0] == " ":
                continue
            x = ((i + 0.5) / W - 0.5) * CW
            rgb = lift(c[1])
            sc.texels.append((c[0], rgb))
            tid = len(sc.texels) - 1
            lum = (0.3 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]) / 255
            sat = (max(rgb) - min(rgb)) / 255
            r2 = (x / (CW * 0.5)) ** 2 + (y / (CH * 0.5)) ** 2
            dome = DOME * max(0.0, 1.0 - r2 * 0.8)
            z = (0.55 - lum) * RELIEF + sat * RELIEF * 0.5 + dome
            phase = rnd.random() * 6.283
            pts.append((x, y, z, tid, phase, 0, rnd.random() < SPARKLES))
            if rnd.random() < BACK_FRAC:
                pts.append((x, y, z - THICK - dome * 1.2, tid, phase, 1, False))
    sc.pts_all = pts
    sc.pts = pts
    sc.CW, sc.CH = CW, CH
    sc.size = None
    return sc


def pick_points(sc, cols, rows):
    """Keep only as many particles as the terminal can actually show."""
    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 2) / 1.5, (cols - 2) / 3.0))
    cells = scale * sc.CH * scale * sc.CW * 2
    frac = min(1.0, MAX_OVERSAMPLE * cells / len(sc.pts_all))
    cut = int(frac * 65536)
    sc.pts = [p for k, p in enumerate(sc.pts_all) if ((k * 2654435761) >> 7) & 0xFFFF < cut]


# ------------------------------------------------------------------ render
def render(sc, t, cols, rows):
    if sc.size != (cols, rows):
        pick_points(sc, cols, rows)
        sc.size = (cols, rows)
    chars = [[" "] * cols for _ in range(rows)]
    sg = [[None] * cols for _ in range(rows)]
    zbuf = [[-1e9] * cols for _ in range(rows)]

    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 2) / 1.5, (cols - 2) / 3.0))
    sx = scale * 2.0
    cx = cols / 2
    cy = view_rows / 2 + 0.03 * scale * math.sin(t * 1.1)

    th = t * SPIN_SPEED
    ang = th + BREATH * math.sin(th)
    tilt = TILT + 0.09 * math.sin(t * 0.45)
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(tilt), math.sin(tilt)
    D = CAM_DIST
    sin = math.sin
    texels, sgr = sc.texels, sc.sgr

    # wind: a travelling wave plus a slow sway of the whole body
    w1, w2 = t * 1.9, t * 1.1
    for x, y, z, tid, ph, back, spark in sc.pts:
        z += RIPPLE * sin(w1 + x * 6.0 + ph * 0.15) * (0.5 + y + 0.5)
        x += 0.5 * RIPPLE * sin(w2 + y * 5.0 + ph * 0.1)
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yt = y * ct - zr * st
        zt = y * st + zr * ct
        f = D / (D - zt)
        col = int(cx + xr * f * sx)
        row = int(cy - yt * f * scale)
        if 0 <= row < view_rows and 0 <= col < cols and zt > zbuf[row][col]:
            zbuf[row][col] = zt
            ch, rgb = texels[tid]
            lvl = 0.55 + 0.45 * (zt + 0.45) / 0.9           # depth fog
            if back:
                lvl *= 0.55
            if spark:
                tw = sin(t * 5.0 + ph * 3)
                if tw > 0.55:
                    lvl += 0.9 * (tw - 0.55)
                    ch = "*" if tw > 0.9 else ch
            lv = int(lvl * 10)
            chars[row][col] = ch
            sg[row][col] = sgr(tid, rgb, 2 if lv < 2 else (16 if lv > 16 else lv))

    mrow = rows - 2
    start = max(0, (cols - len(MESSAGE)) // 2)
    shift = int(t * 6)
    for i, ch in enumerate(MESSAGE):
        if start + i < cols:
            chars[mrow][start + i] = ch
            sg[mrow][start + i] = "\033[38;5;%dm" % MSG_COLORS[(i + shift) % len(MSG_COLORS)]

    out = []
    for r in range(rows):
        rc, rs = chars[r], sg[r]
        last = None
        parts = []
        for c in range(cols):
            ch = rc[c]
            if ch != " " and rs[c] != last:
                last = rs[c]
                parts.append(last)
            parts.append(ch)
        out.append("".join(parts))
    return "\033[H" + "\n".join(out) + RESET


# ------------------------------------------------------------------ main
def detect_truecolor():
    if "--256" in sys.argv:
        return False
    if "--truecolor" in sys.argv:
        return True
    return os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit") or \
        bool(os.environ.get("WT_SESSION"))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else ART_FILE
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        sc = build_scene(path, detect_truecolor())
    except (OSError, ValueError) as e:
        sys.exit(f"Could not load the art: {e}")

    sys.stdout.write("\033[?25l\033[2J")
    start = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            size = shutil.get_terminal_size((80, 30))
            cols, rows = max(20, size.columns - 1), max(12, size.lines - 1)
            if (cols, rows) != last_size:
                sys.stdout.write("\033[2J")
                last_size = (cols, rows)
            sys.stdout.write(render(sc, now - start, cols, rows))
            sys.stdout.flush()
            wait = 1 / FPS - (time.perf_counter() - now)
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET + "\033[?25h\033[2J\033[H")
        print("\033[38;5;220m\u2665\033[0m")


if __name__ == "__main__":
    main()
