#!/usr/bin/env python3
"""Render profile stat cards (dark and light SVG), monochrome, no frame.

- wakatime-*.svg: WakaTime, last 7 days. With WAKATIME_API_KEY set it sums
  the live daily summaries (today included); without it, it falls back to
  the public stats, which WakaTime caches for about a day and which leave
  out today.
- weekdays-*.svg: GitHub contributions by weekday, from a saved GraphQL
  contributionsCollection result (--contrib-json).

Text is JetBrains Mono, embedded from scripts/fonts (an SVG shown as <img>
cannot fetch web fonts).
"""
import argparse
import base64
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

W = 840
PAD = 0  # left/right inset: SVG text lines up with the README headings

THEMES = {
    "dark": dict(bg="#0d1117", card="#161b22", border="#30363d", fg="#e6edf3",
                 muted="#8b949e", track="#21262d", track2="#30363d", accent="#7c9cff", accent2="#5eead4"),
    "light": dict(bg="#ffffff", card="#f6f8fa", border="#d0d7de", fg="#1f2328",
                  muted="#59636e", track="#e7ebef", track2="#d0d7de", accent="#4c6ef5", accent2="#0d9488"),
}
FONT_DIR = Path(__file__).with_name("fonts")  # JetBrains Mono subsets, SIL OFL 1.1 (fonts/OFL.txt)
MONO = "'JBM','JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
RANK = [1.0, 0.55, 0.38, 0.26]  # bar/dot opacity by rank: shades of the text colour


def font_faces():
    """@font-face rules with the subset JetBrains Mono inlined as data URIs."""
    out = []
    for weight, name in [(400, "Regular"), (700, "Bold")]:
        data = base64.b64encode((FONT_DIR / f"JetBrainsMono-{name}.subset.woff2").read_bytes()).decode()
        out.append(f"@font-face{{font-family:'JBM';font-weight:{weight};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "\n".join(out)


def short(seconds):
    m = int(round(seconds / 60))
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def rows(items, limit, skip_other=True):
    out = [x for x in items if not (skip_other and x["name"] == "Other")]
    return [x for x in out if x["percent"] >= 2][:limit]


def bar_list(x, y, width, title, items, t):
    parts = [f'<text x="{x}" y="{y}" class="h">{escape(title)}</text>']
    y += 24
    for i, it in enumerate(items):
        op = RANK[min(i, len(RANK) - 1)]
        pct = max(it["percent"], 0.0)
        bw = max(width * pct / 100, 3)
        parts.append(
            f'<rect x="{x}" y="{y - 8.5}" width="7" height="7" rx="1.5" fill="{t["fg"]}" fill-opacity="{op}"/>'
            f'<text x="{x + 16}" y="{y}" class="n">{escape(it["name"])}</text>'
            f'<text x="{x + width}" y="{y}" class="v" text-anchor="end">{short(it["total_seconds"])}'
            f'<tspan dx="10" class="m">{pct:>3.0f}%</tspan></text>'
            f'<rect x="{x}" y="{y + 8}" width="{width}" height="4" rx="2" fill="{t["track"]}"/>'
            f'<rect x="{x}" y="{y + 8}" width="{bw:.1f}" height="4" rx="2" fill="{t["fg"]}" fill-opacity="{op}"/>'
        )
        y += 34
    return "".join(parts), y


def style(t, extra):
    return f'''<style>
{font_faces()}
text{{font-family:{MONO};fill:{t["fg"]}}}
.m{{font-size:12px;fill:{t["muted"]}}}
.s{{font-size:12.5px;fill:{t["muted"]}}}
{extra}
</style>'''


def render(d, t):
    langs = rows(d.get("languages") or [], 4)
    editors = rows(d.get("editors") or [], 2)
    cats = {c["name"]: c for c in d.get("categories") or []}
    total = d.get("total_seconds_including_other_language") or d.get("total_seconds") or 0
    avg = d.get("daily_average_including_other_language") or d.get("daily_average") or 0
    ai = cats.get("AI Coding", {}).get("total_seconds", 0)
    code = cats.get("Coding", {}).get("total_seconds", 0)
    ai_pct = 100 * ai / (ai + code) if ai + code else 0

    gutter = 48
    col_w = (W - 2 * PAD - gutter) / 2
    left, y_l = bar_list(PAD, 78, col_w, "Languages", langs, t)
    right, y_r = bar_list(PAD + col_w + gutter, 78, col_w, "Editors", editors, t)
    h = max(y_l, y_r) - 14

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}" role="img" aria-label="WakaTime, last 7 days: {short(total)} total, {short(avg)} a day, {ai_pct:.0f}% AI-assisted">
{style(t, f""".big{{font-size:26px;font-weight:700}}
.h{{font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;fill:{t["muted"]}}}
.n{{font-size:13px}}
.v{{font-size:12.5px}}""")}
<text x="{PAD}" y="34" class="big">{short(total)}</text>
<text x="{PAD}" y="34" dx="{len(short(total)) * 15.6 + 16:.0f}" class="s">{short(avg)}/day · {ai_pct:.0f}% AI-assisted</text>
<text x="{W - PAD}" y="34" class="m" text-anchor="end">WakaTime · last 7 days</text>
<line x1="{PAD}" y1="52" x2="{W - PAD}" y2="52" stroke="{t["track"]}"/>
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

    h, base, max_h = 238, 206, 108
    slot = (W - 2 * PAD) / 7
    bw = 48
    bars = [f'<line x1="{PAD}" y1="{base + 0.5}" x2="{W - PAD}" y2="{base + 0.5}" stroke="{t["track2"]}"/>']
    for i, v in enumerate(sums):
        cx = PAD + slot * i + slot / 2
        bh = max(max_h * v / peak, 3)
        is_top = i == top
        share = 100 * v / total if total else 0
        count_style = "" if is_top else f' style="fill:{t["muted"]}"'
        bars.append(
            f'<rect x="{cx - bw / 2:.1f}" y="{base - bh:.1f}" width="{bw}" height="{bh:.1f}" rx="3" '
            f'fill="{t["fg"] if is_top else t["track2"]}"/>'
            f'<text x="{cx:.1f}" y="{base - bh - 22:.1f}" class="c" text-anchor="middle"{count_style}>{v:,}</text>'
            f'<text x="{cx:.1f}" y="{base - bh - 8:.1f}" class="m" text-anchor="middle">{share:.0f}%</text>'
            f'<text x="{cx:.1f}" y="{base + 22}" class="{"d" if is_top else "m"}" text-anchor="middle">{DAYS[i][:3]}</text>'
        )
    label = f"{total:,} contributions"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="Most active on {DAYS[top]}: {label}, last 12 months">
{style(t, """.big{font-size:22px;font-weight:700}
.c{font-size:13.5px;font-weight:700}
.d{font-size:12px;font-weight:700}""")}
<text x="{PAD}" y="30" class="big">Most active on {DAYS[top]}</text>
<text x="{PAD}" y="52" class="s">{label}</text>
<text x="{W - PAD}" y="30" class="m" text-anchor="end">GitHub · last 12 months</text>
{"".join(bars)}
</svg>
'''


def write(out, stem, fn, data):
    for name, theme in THEMES.items():
        (out / f"{stem}-{name}.svg").write_text(fn(data, theme), encoding="utf-8")


def waka_get(url, key=None):
    headers = {"User-Agent": "profile-readme-card"}
    if key:
        headers["Authorization"] = "Basic " + base64.b64encode(key.encode()).decode()
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def from_summaries(days):
    """Fold daily summaries into the shape of the stats endpoint."""
    def fold(field):
        acc = {}
        for day in days:
            for it in day.get(field) or []:
                acc[it["name"]] = acc.get(it["name"], 0) + it["total_seconds"]
        tot = sum(acc.values())
        return [{"name": n, "total_seconds": v, "percent": 100 * v / tot if tot else 0}
                for n, v in sorted(acc.items(), key=lambda kv: -kv[1])]
    per_day = [d["grand_total"]["total_seconds"] for d in days]
    total = sum(per_day)
    active = sum(1 for v in per_day if v > 0) or 1
    return {"languages": fold("languages"), "editors": fold("editors"),
            "categories": fold("categories"), "total_seconds": total,
            "daily_average": total / active}


def fetch_waka(user):
    key = os.environ.get("WAKATIME_API_KEY", "").strip()
    if key:
        try:
            days = waka_get("https://wakatime.com/api/v1/users/current/summaries?range=last_7_days", key)["data"]
            print("WakaTime: live summaries (today included).")
            return from_summaries(days)
        except Exception as e:  # bad key or API hiccup: fall back to public stats
            print(f"WakaTime summaries failed ({e}); using public stats.")
    print("WakaTime: public stats (cached by WakaTime, today excluded).")
    return waka_get(f"https://wakatime.com/api/v1/users/{user}/stats/last_7_days")["data"]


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
        d = json.loads(a.waka_json.read_text())["data"]
    else:
        d = fetch_waka(a.user)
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
