import math
import os
import shutil
import sys
import time

# Usage:  python spin_braille.py [art.txt] [--invert]
#   art.txt   a text file containing your braille art (UTF-8). Default: art.txt
#   --invert  use this if the art is dark dots on a light background

FPS = 24
SPIN_SPEED = 0.6
TILT = 0.30
CAM_DIST = 4.0
MESSAGE = "driss o omar"
ART_FILE = "message2.txt"
INVERT = False
TEX_W = 140        # how many sample points across the picture (more = finer, slower)
RELIEF = 0.10      # bright areas pop forward by this much, gives parallax while spinning
CARD_W = 1.3       # world width of the picture (the scene is about 1.35 wide)
CARD_H_MAX = 1.3

MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
RAMP = " .:-=+*#%@"
RESET = "\033[0m"

_L = (-0.45, 0.6, 0.66)
_n = math.sqrt(sum(v * v for v in _L))
LX, LY, LZ = (v / _n for v in _L)

# braille dot bit -> (dx, dy) inside the 2x4 cell
DOTS = {0x01: (0, 0), 0x02: (0, 1), 0x04: (0, 2), 0x40: (0, 3),
        0x08: (1, 0), 0x10: (1, 1), 0x20: (1, 2), 0x80: (1, 3)}


def load_art(path):
    src = sys.stdin if path == "-" else open(path, encoding="utf-8")
    with src:
        lines = [ln.rstrip("\r\n") for ln in src]
    lines = [ln for ln in lines if any(0x2800 <= ord(c) <= 0x28FF for c in ln)]
    if not lines:
        raise ValueError("no braille characters found in " + path)
    return lines


def decode(lines):
    """Braille text -> grid of 0/1 dots (2 wide x 4 tall per character)."""
    w = max(len(ln) for ln in lines)
    W, H = w * 2, len(lines) * 4
    grid = [[0] * W for _ in range(H)]
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            code = ord(ch) - 0x2800
            if 0 <= code <= 255:
                for bit, (dx, dy) in DOTS.items():
                    if code & bit:
                        grid[r * 4 + dy][c * 2 + dx] = 1
    return grid


def to_texture(grid, tex_w, invert):
    """Average blocks of dots into a smaller grayscale texture (values 0..1)."""
    H, W = len(grid), len(grid[0])
    tex_w = min(tex_w, W)
    tex_h = max(1, round(tex_w * H / W))
    tex = []
    for j in range(tex_h):
        y0, y1 = j * H // tex_h, max(j * H // tex_h + 1, (j + 1) * H // tex_h)
        row = []
        for i in range(tex_w):
            x0, x1 = i * W // tex_w, max(i * W // tex_w + 1, (i + 1) * W // tex_w)
            total = sum(sum(grid[y][x0:x1]) for y in range(y0, y1))
            g = total / ((y1 - y0) * (x1 - x0))
            row.append(1.0 - g if invert else g)
        tex.append(row)
    return tex, W / H


def build_scene(path, invert):
    grid = decode(load_art(path))
    tex, aspect = to_texture(grid, TEX_W, invert)
    tex_h, tex_w = len(tex), len(tex[0])
    cw = CARD_W
    ch = cw / aspect
    if ch > CARD_H_MAX:
        ch = CARD_H_MAX
        cw = ch * aspect
    pts = []
    for j in range(tex_h):
        y = (0.5 - (j + 0.5) / tex_h) * ch
        for i in range(tex_w):
            g = tex[j][i]
            if g < 0.06:
                continue
            x = ((i + 0.5) / tex_w - 0.5) * cw
            pts.append((x, y, (g - 0.5) * RELIEF, g))
    return pts


def render(pts, t, cols, rows):
    chars = [[" "] * cols for _ in range(rows)]
    colors = [[0] * cols for _ in range(rows)]
    zbuf = [[-1e9] * cols for _ in range(rows)]

    view_rows = rows - 2
    scale = max(1.0, min((view_rows - 2) / 1.5, (cols - 2) / 3.0))
    sx_scale = scale * 2.0
    cx = cols / 2
    cy = view_rows / 2

    ang = t * SPIN_SPEED
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(TILT), math.sin(TILT)

    # the card faces +z; its normal after the spin and tilt gives a light factor
    nxr, nzr = -sa, ca
    nyt, nzt = -nzr * st, nzr * ct
    dot = nxr * LX + nyt * LY + nzt * LZ
    light = 0.6 + 0.4 * abs(dot)
    n_ramp = len(RAMP)

    for x, y, z, g in pts:
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yt = y * ct - zr * st
        zt = y * st + zr * ct
        f = CAM_DIST / (CAM_DIST - zt)
        col = int(cx + xr * f * sx_scale)
        row = int(cy - yt * f * scale)
        if 0 <= row < view_rows and 0 <= col < cols and zt > zbuf[row][col]:
            v = min(0.999, g * light)
            zbuf[row][col] = zt
            chars[row][col] = RAMP[int(v * n_ramp)]
            colors[row][col] = 232 + int(v * 23)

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
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else ART_FILE
    invert = INVERT or "--invert" in sys.argv

    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    try:
        pts = build_scene(path, invert)
    except (OSError, ValueError) as e:
        sys.exit(f"Could not load the art: {e}\n"
                 f"Save your braille art as '{path}' next to this script "
                 f"(or run: python spin_braille.py yourfile.txt)")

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
            sys.stdout.write(render(pts, now - start, cols, rows))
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