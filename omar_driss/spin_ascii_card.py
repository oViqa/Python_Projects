"""
STYLE 1 - "Flipping card" (ray / texture-mapping, like the braille script)

Every terminal cell shoots a ray at a flat, cut-out copy of your picture and asks
"which character of the art did I hit?".  Because it samples the original art,
every glyph and colour from the HTML is kept.  The card spins on its Y axis but
lingers on the front and back faces and whips through the edge-on moment, like a
coin or a petal turning in a breeze.  Glossy highlight sweeps across it.

Usage:  python spin_ascii_card.py [image-ascii.html | art.txt] [--256 | --truecolor]
"""
import html as htmllib
import math
import os
import re
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.75       # radians / second of the base turn
EASE = 0.38             # 0 = constant speed, bigger = lingers longer on the faces
TILT = 0.20             # camera tilt (radians); it breathes a little
CAM_DIST = 4.0
BOOST = 1.12            # brighten the picture a little (dark terminal)
GAMMA = 0.85
MESSAGE = "driss o omar"
ART_FILE = "image-ascii.html"

MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
RESET = "\033[0m"
_L = (-0.45, 0.6, 0.66)
_n = math.sqrt(sum(v * v for v in _L))
LX, LY, LZ = (v / _n for v in _L)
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
    sc = Scene()
    sc.H, sc.W = len(rows), len(rows[0])
    sc.CH = 1.0
    sc.CW = sc.W / (2.0 * sc.H)          # a terminal cell is ~twice as tall as wide
    sc.tex = []
    sc.texels = []
    for r in rows:
        line = []
        for c in r:
            if c is None:
                line.append(None)
            else:
                sc.texels.append((c[0], lift(c[1])))
                line.append(len(sc.texels) - 1)
        sc.tex.append(line)
    sc.sgr = make_sgr(truecolor)
    return sc


# ------------------------------------------------------------------ render
def render(sc, t, cols, rows):
    chars = [[" "] * cols for _ in range(rows)]
    sg = [[None] * cols for _ in range(rows)]

    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 1) / 1.18, (cols - 2) / (sc.CW * 2 * 1.10)))
    sx = scale * 2.0
    cx = cols / 2
    cy = view_rows / 2 + 0.02 * scale * math.sin(t * 1.3)

    th = t * SPIN_SPEED
    ang = th - EASE * math.sin(2 * th)
    tilt = TILT + 0.07 * math.sin(t * 0.7)
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(tilt), math.sin(tilt)
    D = CAM_DIST
    invD = 1.0 / D
    cact = ca * ct

    nzr = ca
    dot = (-sa) * LX + (-nzr * st) * LY + (nzr * ct) * LZ
    light = 0.62 + 0.38 * abs(dot)
    if cact < 0:
        light *= 0.62                  # back of the card is a bit dimmer, like paper

    # soft floor shadow that breathes with the spin
    srow = int(cy + 0.60 * scale)
    half = (0.10 + 0.55 * abs(ca)) * sc.CW * sx * 0.5
    for c in range(max(0, int(cx - half)), min(cols, int(cx + half))):
        if 0 <= srow < view_rows:
            k = abs(c - cx) / max(half, 1)
            chars[srow][c] = "-" if k < .6 else "."
            sg[srow][c] = "\033[38;5;%dm" % (238 if k < .6 else 236)

    W, H, CW, CH = sc.W, sc.H, sc.CW, sc.CH
    tex, texels, sgr = sc.tex, sc.texels, sc.sgr
    if abs(cact) > 1e-3:
        for row in range(view_rows):
            py = (cy - (row + 0.5)) / scale
            base = ca * st * py
            for col in range(cols):
                px = (col + 0.5 - cx) / sx
                den = (sa * px + base) * invD + cact
                if -1e-4 < den < 1e-4:
                    continue
                s = cact * D / den
                if s <= 0:
                    continue
                X = px * s * invD
                Y = py * s * invD
                Z = D - s
                zr = -Y * st + Z * ct
                lx = X * ca + zr * sa
                ly = Y * ct + Z * st
                u = int((lx / CW + 0.5) * W)
                v = int((0.5 - ly / CH) * H)
                if 0 <= u < W and 0 <= v < H:
                    tid = tex[v][u]
                    if tid is None:
                        continue
                    gl = math.sin(lx * 4.0 - ly * 2.0 + t * 1.3)
                    gl = gl ** 10 * 0.38 if gl > 0 else 0.0
                    lvl = int((light + gl) * 10)
                    ch, rgb = texels[tid]
                    chars[row][col] = ch
                    sg[row][col] = sgr(tid, rgb, min(14, max(2, lvl)))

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
