#!/usr/bin/env python3
"""Render profile stat cards (dark and light SVG).

- wakatime-*.svg: WakaTime's public last-7-days stats (no token needed).
- weekdays-*.svg: GitHub contributions by weekday, from a saved GraphQL
  contributionsCollection result (--contrib-json).
"""
import argparse
import json
import sys
import urllib.request
from html import escape
from pathlib import Path

W = 840
LANG_COLORS = {
    "C": "#555555", "C++": "#f34b7d", "C#": "#178600", "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a", "Python": "#3572A5", "Rust": "#dea584",
    "Java": "#b07219", "Go": "#00ADD8", "SQL": "#e38c00", "TSQL": "#e38c00",
    "HTML": "#e34c26", "CSS": "#663399", "Markdown": "#083fa1",
    "Shell": "#89e051", "Bash": "#89e051", "JSON": "#cbcb41",
    "SystemVerilog": "#DAE1C2", "Verilog": "#b2b7f8", "TeX": "#3D6117",
    "Jupyter Notebook": "#DA5B0B", "Solidity": "#AA6746", "Kotlin": "#A97BFF",
    "Dart": "#00B4AB", "Lua": "#000080", "Makefile": "#427819", "YAML": "#cb171e",
}
PALETTE = ["#7c9cff", "#5eead4", "#f0abfc", "#fbbf24", "#a3e635", "#fb7185"]

THEMES = {
    "dark": dict(bg="#0d1117", card="#161b22", border="#30363d", fg="#e6edf3",
                 muted="#8b949e", track="#21262d", track2="#30363d", accent="#7c9cff", accent2="#5eead4"),
    "light": dict(bg="#ffffff", card="#f6f8fa", border="#d0d7de", fg="#1f2328",
                  muted="#59636e", track="#e7ebef", track2="#d0d7de", accent="#4c6ef5", accent2="#0d9488"),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"


def short(seconds):
    m = int(round(seconds / 60))
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def color_for(name, i):
    if name in LANG_COLORS and name not in ("C",):
        return LANG_COLORS[name]
    # GitHub's C grey vanishes on dark backgrounds; use the palette instead.
    return PALETTE[i % len(PALETTE)]


def rows(items, limit, skip_other=True):
    out = [x for x in items if not (skip_other and x["name"] == "Other")]
    return [x for x in out if x["percent"] >= 2][:limit]


def bar_list(x, y, width, title, items, t, colored):
    parts = [f'<text x="{x}" y="{y}" class="h">{escape(title)}</text>']
    y += 22
    for i, it in enumerate(items):
        c = color_for(it["name"], i) if colored else (t["accent"] if i == 0 else t["accent2"] if i == 1 else t["muted"])
        pct = max(it["percent"], 0.0)
        bw = max(width * pct / 100, 4)
        parts.append(
            f'<circle cx="{x + 5}" cy="{y - 4}" r="4.5" fill="{c}"/>'
            f'<text x="{x + 16}" y="{y}" class="n">{escape(it["name"])}</text>'
            f'<text x="{x + width}" y="{y}" class="v" text-anchor="end">{short(it["total_seconds"])}'
            f'<tspan dx="10" class="m">{pct:.0f}%</tspan></text>'
            f'<rect x="{x}" y="{y + 8}" width="{width}" height="6" rx="3" fill="{t["track"]}"/>'
            f'<rect x="{x}" y="{y + 8}" width="{bw:.1f}" height="6" rx="3" fill="{c}"/>'
        )
        y += 36
    return "".join(parts), y


def render(d, t):
    langs = rows(d.get("languages") or [], 4)
    editors = rows(d.get("editors") or [], 2)
    cats = {c["name"]: c for c in d.get("categories") or []}
    total = d.get("total_seconds_including_other_language") or d.get("total_seconds") or 0
    avg = d.get("daily_average_including_other_language") or d.get("daily_average") or 0
    ai = cats.get("AI Coding", {}).get("total_seconds", 0)
    code = cats.get("Coding", {}).get("total_seconds", 0)
    ai_pct = 100 * ai / (ai + code) if ai + code else 0

    col_w = 360
    left, y_l = bar_list(40, 104, col_w, "Languages", langs, t, True)
    right, y_r = bar_list(440, 104, col_w, "Editors", editors, t, False)
    h = max(y_l, y_r) + 8

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="WakaTime, last 7 days: {short(total)} total, {short(avg)} a day, {ai_pct:.0f}% AI-assisted">
<style>
text{{font-family:{FONT};fill:{t["fg"]}}}
.big{{font-family:{MONO};font-size:26px;font-weight:700}}
.s{{font-size:13px;fill:{t["muted"]}}}
.h{{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;fill:{t["muted"]}}}
.n{{font-size:13.5px}}
.v{{font-family:{MONO};font-size:12.5px}}
.m{{font-size:12px;fill:{t["muted"]}}}
</style>
<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="12" fill="{t["card"]}" stroke="{t["border"]}"/>
<text x="40" y="56" class="big">{short(total)}</text>
<text x="40" y="56" dx="{len(short(total)) * 15.6 + 18:.0f}" class="s">{short(avg)} a day · {ai_pct:.0f}% AI-assisted</text>
<text x="{W - 40}" y="56" class="m" text-anchor="end">WakaTime · last 7 days</text>
{left}{right}
</svg>
'''


DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def render_weekdays(cal, t):
    """Column chart of GitHub contributions summed by weekday."""
    sums = [0] * 7
    for week in cal["weeks"]:
        for day in week["contributionDays"]:
            sums[(day["weekday"] - 1) % 7] += day["contributionCount"]  # GitHub: 0 = Sunday
    total = sum(sums)
    top = max(range(7), key=lambda i: sums[i])
    peak = max(sums) or 1

    h, base, max_h = 288, 240, 110
    slot = (W - 80) / 7
    bw = 52
    bars = []
    for i, v in enumerate(sums):
        cx = 40 + slot * i + slot / 2
        bh = max(max_h * v / peak, 4)
        fill = t["accent"] if i == top else t["track2"]
        share = 100 * v / total if total else 0
        bars.append(
            f'<rect x="{cx - bw / 2:.1f}" y="{base - bh:.1f}" width="{bw}" height="{bh:.1f}" rx="6" fill="{fill}"/>'
            f'<text x="{cx:.1f}" y="{base - bh - 26:.1f}" class="c" text-anchor="middle">{v:,}</text>'
            f'<text x="{cx:.1f}" y="{base - bh - 9:.1f}" class="v" text-anchor="middle">{share:.0f}%</text>'
            f'<text x="{cx:.1f}" y="{base + 24}" class="{"n" if i == top else "m"}" text-anchor="middle">{DAYS[i][:3]}</text>'
        )
    label = f"{total:,} contributions"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="Most active on {DAYS[top]}: {label}, last 12 months">
<style>
text{{font-family:{FONT};fill:{t["fg"]}}}
.big{{font-size:24px;font-weight:700}}
.s{{font-size:13px;fill:{t["muted"]}}}
.n{{font-size:13px;font-weight:600}}
.v{{font-family:{MONO};font-size:12px;fill:{t["muted"]}}}
.c{{font-family:{MONO};font-size:14px;font-weight:700}}
.m{{font-size:13px;fill:{t["muted"]}}}
</style>
<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="12" fill="{t["card"]}" stroke="{t["border"]}"/>
<text x="40" y="56" class="big">Most active on {DAYS[top]}</text>
<text x="40" y="80" class="s">{label}</text>
<text x="{W - 40}" y="56" class="m" text-anchor="end">GitHub · last 12 months</text>
{"".join(bars)}
</svg>
'''


def write(out, stem, fn, data):
    for name, theme in THEMES.items():
        (out / f"{stem}-{name}.svg").write_text(fn(data, theme), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("user", help="WakaTime username")
    ap.add_argument("out", type=Path)
    ap.add_argument("--waka-json", type=Path, help="saved WakaTime stats instead of fetching")
    ap.add_argument("--contrib-json", type=Path, help="GitHub GraphQL contributionsCollection result")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    failed = False

    if a.waka_json:
        data = json.loads(a.waka_json.read_text())
    else:
        req = urllib.request.Request(
            f"https://wakatime.com/api/v1/users/{a.user}/stats/last_7_days",
            headers={"User-Agent": "profile-readme-card"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    d = data["data"]
    if d.get("languages"):
        write(a.out, "wakatime", render, d)
    else:
        print("WakaTime returned no stats (still computing, or profile private); keeping old card.")
        failed = True

    if a.contrib_json:
        c = json.loads(a.contrib_json.read_text())["data"]["user"]["contributionsCollection"]
        write(a.out, "weekdays", render_weekdays, c["contributionCalendar"])

    sys.exit(1 if failed and not a.contrib_json else 0)


if __name__ == "__main__":
    main()
