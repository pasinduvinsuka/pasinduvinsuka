#!/usr/bin/env python3
"""Render the animated profile banner (dark and light SVG).

Three untitled panels share one 16-second cycle of four 4-second phases:
- Attention: each token in turn is the query; arcs flow to the keys and
  bars under the tokens show the softmax weights.
- Virtual memory: each virtual address in turn is translated; the page
  number changes, the offset is carried through unchanged.
- Fourier: each phase adds one more odd harmonic, so the partial sum
  converges toward a square wave while it scrolls.

Pure CSS animation, so it plays inside GitHub's <img> rendering, and it
holds still on prefers-reduced-motion. Usage: banner.py <out-dir>
"""
import math
import sys
from pathlib import Path

from profile_cards import MONO, THEMES, W

import base64

FONT_DIR = Path(__file__).with_name("fonts")  # JetBrains Mono subsets, SIL OFL 1.1 (fonts/OFL.txt)
MONO = "'JBM','JetBrains Mono'," + MONO


def font_faces():
    """Embed the subset fonts: an SVG shown as <img> cannot fetch web fonts."""
    out = []
    for weight, name in [(400, "Regular"), (700, "Bold")]:
        data = base64.b64encode((FONT_DIR / f"JetBrainsMono-{name}.subset.woff2").read_bytes()).decode()
        out.append(f"@font-face{{font-family:'JBM';font-weight:{weight};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "\n".join(out)

H = 212
PANEL = W / 3
CYCLE = 16  # seconds; 4 phases of 4s, crossfading
CAP_Y = 188

TOKENS = ["how", "do", "LLMs", "work"]
ATTN = [  # row i: how much token i attends to each token (rows sum to 1)
    [0.40, 0.25, 0.25, 0.10],
    [0.15, 0.35, 0.40, 0.10],
    [0.10, 0.20, 0.35, 0.35],
    [0.05, 0.15, 0.55, 0.25],
]
PAGE_MAP = [2, 0, 3, 1]  # virtual page -> physical frame
OFFSETS = [0x3A4, 0x01C, 0xF08, 0x7B2]  # byte offset within the page, per phase


def phase(i, body):
    cls = "ph p0" if i == 0 else "ph"
    return f'<g class="{cls}" style="animation-delay:{CYCLE // 4 * i}s">{body}</g>'


def attention(t):
    cx = [52 + i * 59 for i in range(4)]
    y, base = 112, 168  # token centre, weight-bar baseline
    out = []
    for i in range(4):
        body = []
        for j in range(4):
            w = ATTN[i][j]
            if i != j:
                span = abs(cx[i] - cx[j])
                ctrl = y - 22 - span * 0.5
                body.append(
                    f'<path d="M{cx[i]},{y - 13} Q{(cx[i] + cx[j]) / 2},{ctrl:.0f} {cx[j]},{y - 13}" '
                    f'class="flow" fill="none" stroke="{t["accent"]}" stroke-width="{1 + 7 * w:.1f}" '
                    f'stroke-opacity="{0.3 + w:.2f}" stroke-linecap="round"/>'
                )
            bh = 26 * w / 0.55
            body.append(
                f'<rect x="{cx[j] - 14}" y="{base - bh:.1f}" width="28" height="{bh:.1f}" rx="3" '
                f'class="grow" fill="{t["accent"]}" fill-opacity="{0.35 + w:.2f}"/>'
            )
        body.append(f'<rect x="{cx[i] - 26}" y="{y - 13}" width="52" height="26" rx="13" fill="{t["accent"]}" filter="url(#glow)"/>')
        body.append(f'<text x="{cx[i]}" y="{CAP_Y}" class="f c" text-anchor="middle">q = {TOKENS[i]}</text>')
        out.append(phase(i, "".join(body)))
    for i, tok in enumerate(TOKENS):
        out.append(
            f'<rect x="{cx[i] - 26}" y="{y - 13}" width="52" height="26" rx="13" fill="none" stroke="{t["border"]}"/>'
            f'<text x="{cx[i]}" y="{y + 4.5}" class="tok" text-anchor="middle">{tok}</text>'
        )
    out.append(f'<line x1="{cx[0] - 26}" y1="{base}" x2="{cx[3] + 26}" y2="{base}" stroke="{t["track2"]}"/>')
    return "".join(out)


def virtual_memory(t):
    x0 = PANEL
    vx, px, bw, bh = x0 + 34, x0 + 186, 60, 22
    ys = [40 + k * 30 for k in range(4)]

    def curve(v, p):
        return (f'M{vx + bw},{ys[v] + bh / 2} C{vx + bw + 46},{ys[v] + bh / 2} '
                f'{px - 46},{ys[p] + bh / 2} {px},{ys[p] + bh / 2}')

    out = [f'<path d="{curve(v, p)}" fill="none" stroke="{t["track2"]}" stroke-width="1.5"/>'
           for v, p in enumerate(PAGE_MAP)]
    for v, p in enumerate(PAGE_MAP):
        off = OFFSETS[v]
        out.append(phase(v,
            f'<path d="{curve(v, p)}" fill="none" stroke="{t["accent2"]}" stroke-width="2" stroke-opacity=".45"/>'
            f'<path d="{curve(v, p)}" pathLength="100" class="pulse" fill="none" stroke="{t["accent2"]}" '
            f'stroke-width="4" stroke-linecap="round" filter="url(#glow)"/>'
            f'<rect x="{vx}" y="{ys[v]}" width="{bw}" height="{bh}" rx="5" fill="{t["accent2"]}" fill-opacity=".18" stroke="{t["accent2"]}"/>'
            f'<rect x="{px}" y="{ys[p]}" width="{bw}" height="{bh}" rx="5" fill="{t["accent2"]}" fill-opacity=".18" stroke="{t["accent2"]}" class="land"/>'
            f'<text x="{x0 + PANEL / 2}" y="{CAP_Y}" class="f c" text-anchor="middle">'
            f'0x<tspan class="hi2">{v}</tspan>{off:03X} → 0x<tspan class="hi2">{p}</tspan>{off:03X}</text>'
        ))
    for k in range(4):
        out.append(
            f'<rect x="{vx}" y="{ys[k]}" width="{bw}" height="{bh}" rx="5" fill="none" stroke="{t["border"]}"/>'
            f'<text x="{vx + bw / 2}" y="{ys[k] + 15}" class="lbl" text-anchor="middle">page {k}</text>'
            f'<rect x="{px}" y="{ys[k]}" width="{bw}" height="{bh}" rx="5" fill="none" stroke="{t["border"]}"/>'
            f'<text x="{px + bw / 2}" y="{ys[k] + 15}" class="lbl" text-anchor="middle">frame {k}</text>'
        )
    return "".join(out)


def wave(x_start, width, period, amp, cy, harmonics):
    pts = []
    for s in range(int(width) + 1):
        th = 2 * math.pi * s / period
        yv = sum(math.sin(k * th) / k for k in harmonics) * amp * 4 / math.pi
        pts.append(f"{x_start + s:.0f},{cy - yv:.1f}")
    return "M" + " L".join(pts)


def fourier(t):
    x0 = 2 * PANEL
    left, width, period, cy, amp = x0 + 28, PANEL - 56, 112, 96, 34
    span = width + period
    ks = [1, 3, 5, 7]
    out = [f'<clipPath id="fc"><rect x="{left}" y="36" width="{width}" height="128"/></clipPath>',
           f'<line x1="{left}" y1="{cy}" x2="{left + width}" y2="{cy}" stroke="{t["track2"]}" stroke-dasharray="2 4"/>',
           f'<line x1="{left}" y1="{cy - amp}" x2="{left + width}" y2="{cy - amp}" stroke="{t["track"]}"/>',
           f'<line x1="{left}" y1="{cy + amp}" x2="{left + width}" y2="{cy + amp}" stroke="{t["track"]}"/>']
    for n in range(4):
        newest = ks[n]
        body = (
            f'<g clip-path="url(#fc)"><g class="scroll">'
            f'<path d="{wave(left, span, period, amp, cy, [newest])}" fill="none" stroke="{t["muted"]}" stroke-opacity=".55" stroke-width="1.2"/>'
            f'<path d="{wave(left, span, period, amp, cy, ks[:n + 1])}" fill="none" stroke="{t["accent"]}" stroke-width="2.5" stroke-linejoin="round" filter="url(#glow)"/>'
            f'</g></g>'
            f'<text x="{x0 + PANEL / 2}" y="{CAP_Y}" class="f c" text-anchor="middle">'
            f'Σ sin(kt)/k,  k = {", ".join(str(k) for k in ks[:n + 1])}</text>'
        )
        out.append(phase(n, body))
    return "".join(out)


def render(t):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated sketches: tokens attending to each other, virtual addresses translated to physical frames, and a Fourier series converging to a square wave">
<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<style>
{font_faces()}
text{{font-family:{MONO};fill:{t["fg"]}}}
.tok{{font-family:{MONO};font-size:12px}}
.lbl{{font-family:{MONO};font-size:11px;fill:{t["muted"]}}}
.f{{font-family:{MONO};font-size:12px;fill:{t["muted"]}}}
.hi2{{fill:{t["accent2"]};font-weight:700}}
.ph{{opacity:0;animation:ph {CYCLE}s ease-in-out infinite}}
@keyframes ph{{0%{{opacity:0}}7%,25%{{opacity:1}}32%,100%{{opacity:0}}}}
.c{{animation:cap {CYCLE}s ease-in-out infinite;animation-delay:inherit}}
@keyframes cap{{0%,1%{{opacity:0}}5%,21%{{opacity:1}}24%,100%{{opacity:0}}}}
.flow{{stroke-dasharray:5 5;animation:flow 3s linear infinite}}
@keyframes flow{{to{{stroke-dashoffset:-10}}}}
.grow{{transform-box:fill-box;transform-origin:bottom;animation:grow {CYCLE}s cubic-bezier(.2,.7,.3,1) infinite;animation-delay:inherit}}
@keyframes grow{{0%,2%{{transform:scaleY(0)}}14%,100%{{transform:scaleY(1)}}}}
.pulse{{stroke-dasharray:14 100;animation:pulse {CYCLE}s ease-in-out infinite;animation-delay:inherit}}
@keyframes pulse{{0%,3%{{stroke-dashoffset:14}}19%,100%{{stroke-dashoffset:-100}}}}
.land{{animation:land {CYCLE}s ease-in-out infinite;animation-delay:inherit}}
@keyframes land{{0%,16%{{fill-opacity:0}}21%,100%{{fill-opacity:.25}}}}
.scroll{{animation:scroll 12s linear infinite}}
@keyframes scroll{{to{{transform:translateX(-112px)}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.p0{{opacity:1}}}}
</style>
<line x1="{PANEL:.0f}" y1="28" x2="{PANEL:.0f}" y2="{H - 28}" stroke="{t["track"]}"/>
<line x1="{2 * PANEL:.0f}" y1="28" x2="{2 * PANEL:.0f}" y2="{H - 28}" stroke="{t["track"]}"/>
{attention(t)}
{virtual_memory(t)}
{fourier(t)}
</svg>
'''


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (out / f"banner-{name}.svg").write_text(render(theme), encoding="utf-8")


if __name__ == "__main__":
    main()
