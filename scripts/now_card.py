#!/usr/bin/env python3
"""Render the README's "Currently" list as SVG (dark and light) in JetBrains Mono.

GitHub strips fonts from README text, so the list is drawn with the same
embedded font as the banner and stat cards. Edit NOW and re-run:
    python3 scripts/now_card.py assets
"""
import sys
from html import escape
from pathlib import Path

from profile_cards import MONO, PAD, THEMES, W, font_faces

NOW = [
    "Learning C and computer systems from first principles",
    "Exploring how LLMs work, from scratch",
    "Studying signals and other low-level ideas",
    "Building my final-year project",
]
STEP = 28


def render(t):
    h = STEP * len(NOW) + 6
    rows = "".join(
        f'<text x="{PAD}" y="{20 + i * STEP}" class="k">{i + 1:02d}</text>'
        f'<text x="{PAD + 36}" y="{20 + i * STEP}">{escape(item)}</text>'
        for i, item in enumerate(NOW)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="Currently: {escape("; ".join(NOW))}">
<style>
{font_faces()}
text{{font-family:{MONO};font-size:14px;fill:{t["fg"]}}}
.k{{fill:{t["muted"]};font-size:12.5px}}
</style>
{rows}
</svg>
'''


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (out / f"now-{name}.svg").write_text(render(theme), encoding="utf-8")


if __name__ == "__main__":
    main()
