#!/usr/bin/env python3
"""Render the animated profile banner (dark and light SVG), monochrome.

Three real diagrams, each with its own calm loop:
- Transformer block (Vaswani et al. 2017): a forward pass travels up
  Embedding -> Multi-Head Attention -> Add & Norm -> Feed Forward ->
  Add & Norm -> Linear -> Softmax, residual paths lighting as it passes;
  beside it, three heads' causal attention matrices softmax(QK^T/sqrt d).
- x86-64 four-level page walk: a 48-bit virtual address is split into
  PML4/PDPT/PD/PT indices and an offset; CR3 starts the walk, each index
  selects an entry that points to the next table, ending at the frame.
- Fourier epicycles: phasors of radius 4A/(k*pi), k = 1,3,5,7, rotate at
  k*omega; the tip traces the square-wave partial sum to the right.

Pure CSS animation, so it plays inside GitHub's <img> rendering, and it
holds still on prefers-reduced-motion. Usage: banner.py <out-dir>
"""
import base64
import math
import sys
from html import escape
from pathlib import Path

from profile_cards import MONO, THEMES, W

FONT_DIR = Path(__file__).with_name("fonts")  # JetBrains Mono subsets, SIL OFL 1.1 (fonts/OFL.txt)
MONO = "'JBM','JetBrains Mono'," + MONO

H = 250
PANEL = W / 3
KF = []  # generated @keyframes


def font_faces():
    """Embed the subset fonts: an SVG shown as <img> cannot fetch web fonts."""
    out = []
    for weight, name in [(400, "Regular"), (700, "Bold")]:
        data = base64.b64encode((FONT_DIR / f"JetBrainsMono-{name}.subset.woff2").read_bytes()).decode()
        out.append(f"@font-face{{font-family:'JBM';font-weight:{weight};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "\n".join(out)


def window(name, dur, on, off, fade=2.0):
    """Class that is visible from on% to off% of a dur-second loop."""
    a, b = max(on - fade, 0), min(off + fade, 100)
    KF.append(f"@keyframes {name}{{0%,{a:.1f}%{{opacity:0}}{on:.1f}%,{off:.1f}%{{opacity:1}}{b:.1f}%,100%{{opacity:0}}}}"
              f".{name}{{opacity:0;animation:{name} {dur}s ease-in-out infinite}}")
    return name


# ---------------------------------------------------------------- transformer
def transformer(t):
    bx, bw, cxm = 22, 142, 22 + 71
    boxes = [  # (label, top, height), bottom to top
        ("Embedding + PE", 208, 20),
        ("Multi-Head Attention", 164, 20),
        ("Add & Norm", 136, 18),
        ("Feed Forward", 100, 20),
        ("Add & Norm", 72, 18),
        ("Linear", 36, 18),
        ("Softmax", 10, 18),
    ]
    y0, y1, dur, travel = 228, 10, 8, 70.0  # pulse path, loop, % of loop spent travelling

    def frac(y):
        return travel * (y0 - y) / (y0 - y1)

    out = [
        f'<rect x="{bx - 8}" y="62" width="{bw + 26}" height="130" rx="8" fill="none" stroke="{t["track2"]}" stroke-dasharray="3 3"/>',
        f'<text x="{bx + bw + 18}" y="203" class="s" text-anchor="end">×N</text>',
        f'<line x1="{cxm}" y1="{y0}" x2="{cxm}" y2="{y1}" stroke="{t["track2"]}" stroke-width="1.5"/>',
    ]
    res = [(196, 145, 164), (127, 81, 156)]  # residual: branch y, join y (Add & Norm centre)
    for yb, yj, _ in res:
        out.append(f'<path d="M{cxm},{yb} H{bx + bw + 10} V{yj} H{bx + bw}" fill="none" stroke="{t["track2"]}" stroke-width="1.5"/>')
    for i, (label, top, h) in enumerate(boxes):
        out.append(f'<rect x="{bx}" y="{top}" width="{bw}" height="{h}" rx="4" fill="{t["bg"]}" stroke="{t["border"]}"/>')
        on = frac(top + h / 2)
        cls = window(f"tb{i}", dur, on - 3, on + 7)
        out.append(f'<rect x="{bx}" y="{top}" width="{bw}" height="{h}" rx="4" fill="{t["fg"]}" fill-opacity=".14" stroke="{t["fg"]}" class="{cls}"/>')
        out.append(f'<text x="{cxm}" y="{top + h / 2 + 3.8}" class="bx" text-anchor="middle">{escape(label)}</text>')
    for k, (yb, yj, _) in enumerate(res):
        cls = window(f"tr{k}", dur, frac(yb) - 2, frac(yj) + 6)
        out.append(f'<path d="M{cxm},{yb} H{bx + bw + 10} V{yj} H{bx + bw}" fill="none" stroke="{t["fg"]}" stroke-width="1.8" class="{cls}"/>')
    # the activation travelling up the stack
    KF.append(f"@keyframes tp{{0%{{stroke-dashoffset:10}}{travel}%,100%{{stroke-dashoffset:-100}}}}"
              f"@keyframes tpo{{0%,{travel - 2}%{{opacity:1}}{travel + 3}%,100%{{opacity:0}}}}"
              f".tp{{stroke-dasharray:10 100;animation:tp {dur}s linear infinite,tpo {dur}s linear infinite}}")
    out.append(f'<path d="M{cxm},{y0} V{y1}" pathLength="100" class="tp" fill="none" stroke="{t["fg"]}" stroke-width="4" stroke-linecap="round" filter="url(#glow)"/>')

    # attention heads: causal 6x6 softmax(QK^T / sqrt d), one per forward pass
    n, cs, hx, hy = 6, 11, 196, 78
    heads = [
        lambda i, j: 3.0 if j == i - 1 else (1.2 if j == i else 0.0),   # previous-token head
        lambda i, j: 3.2 if j == 0 else 0.3 * (j == i),                 # first-token (sink) head
        lambda i, j: 0.35 * j,                                          # diffuse, recency-leaning
    ]
    out.append(f'<text x="{hx + n * cs / 2}" y="{hy - 9}" class="s" text-anchor="middle">QK^T/√d</text>')
    for i in range(n):
        for j in range(n):
            if j > i:
                out.append(f'<rect x="{hx + j * cs}" y="{hy + i * cs}" width="{cs - 1.5}" height="{cs - 1.5}" rx="1.5" fill="none" stroke="{t["track"]}"/>')
    for h, score in enumerate(heads):
        cells = []
        for i in range(n):
            ex = [math.exp(score(i, j)) for j in range(i + 1)]
            z = sum(ex)
            for j in range(i + 1):
                cells.append(f'<rect x="{hx + j * cs}" y="{hy + i * cs}" width="{cs - 1.5}" height="{cs - 1.5}" rx="1.5" '
                             f'fill="{t["fg"]}" fill-opacity="{0.08 + 0.92 * ex[j] / z:.2f}"/>')
        cls = window(f"hd{h}", 3 * dur, h * 100 / 3 + 1, (h + 1) * 100 / 3 - 2)
        cells.append(f'<text x="{hx + n * cs / 2}" y="{hy + n * cs + 16}" class="s" text-anchor="middle">head {h + 1}</text>')
        out.append(f'<g class="{cls}">{"".join(cells)}</g>')
    return "".join(out)


# ------------------------------------------------------------------ page walk
VA = 0x00007FFDE3A41B58
FRAME = 0x3A41F  # physical frame number the walk ends at


def page_walk(t):
    x0 = PANEL
    cw, gap = 40, 12
    cols = [x0 + 16 + k * (cw + gap) for k in range(5)]
    idx = [(VA >> s) & 511 for s in (39, 30, 21, 12)] + [VA & 0xFFF]
    names = ["PML4", "PDPT", "PD", "PT", "offset"]
    vals = [f"{v:03X}" for v in idx]
    rows, rh, ty = 7, 18, 76
    erow = [v * rows // 512 for v in idx[:4]] + [idx[4] * rows // 4096]
    ey = [ty + r * rh for r in erow]
    dur = 10
    on = [8 + 14 * k for k in range(5)]
    off = 90

    out = []
    for k in range(5):
        x = cols[k]
        out.append(f'<line x1="{x + cw / 2}" y1="50" x2="{x + cw / 2}" y2="{ty}" stroke="{t["track2"]}" stroke-dasharray="2 3"/>')
        out.append(f'<rect x="{x}" y="16" width="{cw}" height="34" rx="4" fill="none" stroke="{t["border"]}"/>'
                   f'<text x="{x + cw / 2}" y="29" class="s" text-anchor="middle">{names[k]}</text>'
                   f'<text x="{x + cw / 2}" y="43" class="v" text-anchor="middle">{vals[k]}</text>')
        out.append(f'<rect x="{x}" y="{ty}" width="{cw}" height="{rows * rh}" rx="4" fill="{t["bg"]}" stroke="{t["border"]}"/>')
        for r in range(1, rows):
            out.append(f'<line x1="{x}" y1="{ty + r * rh}" x2="{x + cw}" y2="{ty + r * rh}" stroke="{t["track"]}"/>')
    out.append(f'<text x="{cols[0] + cw / 2}" y="{ty + rows * rh + 24}" class="s" text-anchor="middle">CR3</text>'
               f'<line x1="{cols[0] + cw / 2}" y1="{ty + rows * rh + 14}" x2="{cols[0] + cw / 2}" y2="{ty + rows * rh + 2}" stroke="{t["track2"]}"/>'
               f'<text x="{cols[4] + cw / 2}" y="{ty + rows * rh + 24}" class="s" text-anchor="middle">4K page</text>')

    def chain(k):  # entry k -> entry k+1
        xa, ya, xb, yb = cols[k] + cw, ey[k] + rh / 2, cols[k + 1], ey[k + 1] + rh / 2
        return f'M{xa},{ya} C{xa + 8},{ya} {xb - 8},{yb} {xb},{yb}'

    for k in range(5):
        x = cols[k]
        cls = window(f"pw{k}", dur, on[k], off)
        g = [f'<rect x="{x}" y="16" width="{cw}" height="34" rx="4" fill="{t["fg"]}" fill-opacity=".14" stroke="{t["fg"]}"/>',
             f'<line x1="{x + cw / 2}" y1="50" x2="{x + cw / 2}" y2="{ty}" stroke="{t["fg"]}" stroke-width="1.5"/>',
             f'<rect x="{x}" y="{ey[k]}" width="{cw}" height="{rh}" fill="{t["fg"]}" fill-opacity=".3" stroke="{t["fg"]}"/>']
        if k == 0:
            g.append(f'<line x1="{x + cw / 2}" y1="{ty + rows * rh + 14}" x2="{x + cw / 2}" y2="{ty + rows * rh + 2}" stroke="{t["fg"]}" stroke-width="1.5"/>')
        else:
            g.append(f'<path d="{chain(k - 1)}" fill="none" stroke="{t["fg"]}" stroke-width="1.5" filter="url(#glow)"/>')
        out.append(f'<g class="{cls}">{"".join(g)}</g>')
    for k in range(4):
        out.append(f'<path d="{chain(k)}" fill="none" stroke="{t["track2"]}" stroke-width="1"/>')

    pa = (FRAME << 12) | idx[4]
    mid = x0 + PANEL / 2
    out.append(f'<text x="{mid - 6}" y="242" class="f" text-anchor="end">0x{VA:X}</text>')
    cls = window("pwa", dur, 78, off)
    out.append(f'<text x="{mid - 2}" y="242" class="f {cls}"><tspan>→ </tspan><tspan class="hi">0x{pa:X}</tspan></text>')
    return "".join(out)


# ------------------------------------------------------------------ epicycles
def epicycles(t):
    x0 = 2 * PANEL
    cx, cy, amp = x0 + 66, 118, 34
    xa, xe = x0 + 160, x0 + PANEL - 14
    ks = [1, 3, 5, 7]
    r = [4 * amp / (math.pi * k) for k in ks]
    T = 9.0
    P = xe - xa  # one period of the wave fills the plot
    v = P / T

    def f(tt):
        return sum(rk * math.sin(k * 2 * math.pi * tt / T) for rk, k in zip(r, ks))

    # relative spin of each nested phasor: k_n - k_(n-1) turns per period
    rel = [ks[0]] + [ks[i] - ks[i - 1] for i in range(1, 4)]
    for i, m in enumerate(rel):
        KF.append(f".sp{i}{{animation:spin {T / m:.3f}s linear infinite}}")
    KF.append("@keyframes spin{to{transform:rotate(-360deg)}}"
              f"@keyframes unspin{{to{{transform:rotate({360}deg)}}}}"
              f".up{{animation:unspin {T / ks[-1]:.3f}s linear infinite}}"
              f"@keyframes wv{{to{{transform:translateX({P:.1f}px)}}}}"
              f".wv{{animation:wv {T}s linear infinite}}")

    out = [f'<clipPath id="ec"><rect x="{x0 + 4}" y="20" width="{xa - x0 - 4}" height="200"/></clipPath>',
           f'<clipPath id="wc"><rect x="{xa}" y="20" width="{P}" height="200"/></clipPath>',
           f'<line x1="{xa}" y1="{cy}" x2="{xe}" y2="{cy}" stroke="{t["track2"]}" stroke-dasharray="2 4"/>',
           f'<line x1="{xa}" y1="{cy - 62}" x2="{xa}" y2="{cy + 62}" stroke="{t["track"]}"/>']
    # nested phasors
    inner = (f'<g class="up"><line x1="0" y1="0" x2="300" y2="0" stroke="{t["muted"]}" stroke-opacity=".6" stroke-dasharray="2 3"/>'
             f'<circle r="3.2" fill="{t["fg"]}" filter="url(#glow)"/></g>')
    for i in reversed(range(4)):
        inner = (f'<circle r="{r[i]:.2f}" fill="none" stroke="{t["track2"]}"/>'
                 f'<g class="sp{i}"><line x1="0" y1="0" x2="{r[i]:.2f}" y2="0" stroke="{t["fg"]}" stroke-opacity=".75" stroke-width="1.3"/>'
                 f'<circle r="1.6" fill="{t["fg"]}"/>'
                 f'<g transform="translate({r[i]:.2f},0)">{inner}</g></g>')
    out.append(f'<g clip-path="url(#ec)"><g transform="translate({cx},{cy})">{inner}</g></g>')
    # traced wave: screen x = xa + d shows f(t - d/v); path is static, scrolls right
    pts = []
    s = xa - P
    while s <= xe + 0.5:
        pts.append(f"{s:.1f},{cy - f((xa - s) / v):.1f}")
        s += 1
    out.append(f'<g clip-path="url(#wc)"><g class="wv"><path d="M{" L".join(pts)}" fill="none" stroke="{t["fg"]}" stroke-width="2" stroke-linejoin="round"/></g></g>')
    out.append(f'<text x="{x0 + PANEL / 2}" y="242" class="f" text-anchor="middle">Σ 4/(πk)·sin(kωt),  k = 1, 3, 5, 7</text>')
    return "".join(out)


def render(t):
    t = dict(t)
    KF.clear()
    body = transformer(t) + page_walk(t) + epicycles(t)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated diagrams: a Transformer block with attention heads, an x86-64 four-level page walk, and Fourier epicycles tracing a square wave">
<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<style>
{font_faces()}
text{{font-family:{MONO};fill:{t["fg"]}}}
.bx{{font-size:10.5px}}
.s{{font-size:9.5px;fill:{t["muted"]}}}
.v{{font-size:11px;font-weight:700}}
.f{{font-size:11px;fill:{t["muted"]}}}
.hi{{fill:{t["fg"]};font-weight:700}}
{"".join(KF)}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<line x1="{PANEL:.0f}" y1="16" x2="{PANEL:.0f}" y2="{H - 16}" stroke="{t["track"]}"/>
<line x1="{2 * PANEL:.0f}" y1="16" x2="{2 * PANEL:.0f}" y2="{H - 16}" stroke="{t["track"]}"/>
{body}
</svg>
'''


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (out / f"banner-{name}.svg").write_text(render(theme), encoding="utf-8")


if __name__ == "__main__":
    main()
