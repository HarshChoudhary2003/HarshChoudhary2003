"""Draws profile/streak.svg: current daily streak, longest streak, total contributions,
and a 90-day daily contributions & streak-run graph from the GitHub GraphQL API.
Standard library only.

Usage: GITHUB_TOKEN=... python3 scripts/streak.py <github-user> <output.svg> [--accent "#00d4ff"]
"""
import datetime as dt
import math
import os
import sys

from city import appear, countup, fetch

ACCENT = "#00d4ff"
FONT = 'font-family="Segoe UI,Helvetica,Arial,sans-serif"'
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'


def fmt_date(iso):
    d = dt.date.fromisoformat(iso)
    return d.strftime("%d %b %Y").lstrip("0")


def fmt_short(iso):
    d = dt.date.fromisoformat(iso)
    return d.strftime("%d %b").lstrip("0")


def compute_streaks(days):
    """Compute current streak (with today-grace if today is 0), longest streak, and runs."""
    if not days:
        return {
            "cur": 0, "cur_start": "", "cur_end": "",
            "best": 0, "best_start": "", "best_end": "",
            "today": {"date": dt.date.today().isoformat(), "contributionCount": 0},
            "first": "", "last": "",
        }

    best, best_s, best_e = 0, "", ""
    run, run_s = 0, ""
    for d in days:
        if d["contributionCount"] > 0:
            if run == 0:
                run_s = d["date"]
            run += 1
            if run >= best:
                best, best_s, best_e = run, run_s, d["date"]
        else:
            run = 0

    # Current streak: ends today if today > 0, else ends yesterday if yesterday > 0
    end_idx = len(days) - 1
    if days[end_idx]["contributionCount"] == 0 and end_idx > 0 and days[end_idx - 1]["contributionCount"] > 0:
        end_idx -= 1

    cur, cur_s, cur_e = 0, "", ""
    if days[end_idx]["contributionCount"] > 0:
        i = end_idx
        while i >= 0 and days[i]["contributionCount"] > 0:
            cur += 1
            i -= 1
        cur_s = days[i + 1]["date"]
        cur_e = days[end_idx]["date"]

    return {
        "cur": cur,
        "cur_start": cur_s,
        "cur_end": cur_e,
        "best": best,
        "best_start": best_s,
        "best_end": best_e,
        "today": days[-1],
        "first": days[0]["date"],
        "last": days[-1]["date"],
    }


def render(d):
    W, H = 1200, 504
    days = [day for w in d["weeks"] for day in w["contributionDays"]]
    st = compute_streaks(days)

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Daily streak and 90-day contribution graph">',
        '<defs>'
        '<linearGradient id="sbg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#161c4e"/><stop offset=".55" stop-color="#0b1030"/><stop offset="1" stop-color="#060a16"/>'
        '</linearGradient>'
        '<pattern id="spd" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#ffffff" fill-opacity=".06"/></pattern>'
        f'<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity=".34"/><stop offset="1" stop-color="{ACCENT}" stop-opacity=".02"/>'
        '</linearGradient>'
        f'<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity=".85"/><stop offset="1" stop-color="#3de0ff" stop-opacity=".22"/>'
        '</linearGradient>'
        f'<radialGradient id="sglow"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".26"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
        '</defs>',
        f'<rect width="{W}" height="{H}" rx="18" fill="url(#sbg)"/>',
        f'<rect width="{W}" height="{H}" rx="18" fill="url(#spd)"/>',
        f'<circle cx="600" cy="144" r="190" fill="url(#sglow)"/>',
    ]

    # Header
    o.append(f'<text x="34" y="42" {MONO} font-size="15" font-weight="600" fill="{ACCENT}">~/daily-streak</text>')
    o.append(f'<text x="{W - 34}" y="42" {MONO} font-size="12" fill="#8f9bc4" text-anchor="end">daily streak &amp; 90-day contribution graph · updated {dt.date.today():%d %b %Y}</text>')

    # Top 3 cards: Total (12m), Current Daily Streak, Longest Streak
    cy0, ch, cw, gap = 64, 162, 364, 20
    xs = [34, 34 + cw + gap, 34 + 2 * (cw + gap)]

    # Card 1: Total Contributions
    x1 = xs[0]
    span_txt = f"{fmt_short(st['first'])} – {fmt_date(st['last'])}" if st["first"] else ""
    c1 = (
        f'<rect x="{x1}" y="{cy0}" width="{cw}" height="{ch}" rx="16" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".12"/>'
        f'<text x="{x1 + cw / 2}" y="{cy0 + 28}" {MONO} font-size="12" fill="#9aa0c4" text-anchor="middle">TOTAL CONTRIBUTIONS (12M)</text>'
        f'<text x="{x1 + cw / 2}" y="{cy0 + 124}" {FONT} font-size="13" fill="#c9cde6" text-anchor="middle">{d["active"]} active days</text>'
        f'<text x="{x1 + cw / 2}" y="{cy0 + 144}" {MONO} font-size="11" fill="#6d7190" text-anchor="middle">{span_txt}</text>'
    )
    o.append(appear(c1, 0.15))
    o.append(countup(x1 + cw / 2, cy0 + 94, d["total"], 0.35, 42, "#ffffff", anchor="middle"))

    # Card 2: Current Daily Streak (hero ring)
    x2 = xs[1]
    cx2, cy2, r2 = x2 + cw / 2, cy0 + 82, 36
    circ = 2 * math.pi * r2
    today_cnt = st["today"]["contributionCount"]
    if st["cur"] > 0:
        cur_range = fmt_short(st["cur_start"]) if st["cur_start"] == st["cur_end"] else f"{fmt_short(st['cur_start'])} – {fmt_short(st['cur_end'])}"
        today_txt = f"today: {today_cnt} contribution{'s' if today_cnt != 1 else ''}" if today_cnt > 0 else "today: 0 yet · streak active"
    else:
        cur_range = "no active streak"
        today_txt = f"today: {today_cnt} contributions"

    # Ring progress: visual arc scaled up to 30 days (full ring at 30+ days)
    arc = circ if st["cur"] == 0 else max(circ * min(st["cur"], 30) / 30, circ * 0.18)
    c2 = (
        f'<rect x="{x2}" y="{cy0}" width="{cw}" height="{ch}" rx="16" fill="{ACCENT}" fill-opacity=".06" stroke="{ACCENT}" stroke-opacity=".42"/>'
        f'<text x="{cx2}" y="{cy0 + 26}" {MONO} font-size="12" font-weight="600" fill="{ACCENT}" text-anchor="middle">CURRENT DAILY STREAK</text>'
        f'<circle cx="{cx2}" cy="{cy2}" r="{r2}" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="6"/>'
        f'<circle cx="{cx2}" cy="{cy2}" r="{r2}" fill="none" stroke="{ACCENT}" stroke-width="6" stroke-linecap="round" '
        f'stroke-dasharray="0 {circ:.1f}" transform="rotate(-90 {cx2} {cy2})">'
        f'<animate attributeName="stroke-dasharray" from="0 {circ:.1f}" to="{arc:.1f} {circ:.1f}" begin="0.45s" dur=".9s" fill="freeze"/>'
        '</circle>'
        f'<path d="M{cx2} {cy2 - r2 - 7} c3 4 4 7 0 11 c-4 -4 -3 -7 0 -11z" fill="#ff7a45"/>'
        f'<text x="{cx2}" y="{cy0 + 134}" {FONT} font-size="13" fill="#ffffff" text-anchor="middle">{cur_range}</text>'
        f'<text x="{cx2}" y="{cy0 + 151}" {MONO} font-size="11" fill="#9aa0c4" text-anchor="middle">{today_txt}</text>'
    )
    o.append(appear(c2, 0.25))
    o.append(countup(cx2, cy2 + 10, st["cur"], 0.45, 28, ACCENT, anchor="middle"))

    # Card 3: Longest Streak
    x3 = xs[2]
    best_range = (
        f"{fmt_short(st['best_start'])} – {fmt_date(st['best_end'])}"
        if st["best"] > 0 else "—"
    )
    peak_txt = f"peak day: {d['peak']['contributionCount']} on {fmt_short(d['peak']['date'])}" if d["peak"]["contributionCount"] else ""
    c3 = (
        f'<rect x="{x3}" y="{cy0}" width="{cw}" height="{ch}" rx="16" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".12"/>'
        f'<text x="{x3 + cw / 2}" y="{cy0 + 28}" {MONO} font-size="12" fill="#9aa0c4" text-anchor="middle">LONGEST STREAK</text>'
        f'<text x="{x3 + cw / 2}" y="{cy0 + 124}" {FONT} font-size="13" fill="#c9cde6" text-anchor="middle">{best_range}</text>'
        f'<text x="{x3 + cw / 2}" y="{cy0 + 144}" {MONO} font-size="11" fill="#6d7190" text-anchor="middle">{peak_txt}</text>'
    )
    o.append(appear(c3, 0.35))
    o.append(countup(x3 + cw / 2, cy0 + 94, st["best"], 0.55, 42, "#ffffff", anchor="middle", suffix="d"))

    # Bottom Section: 90-Day Daily Contribution & Streak Graph
    gx, gy, gw, gh = 34, 244, 1132, 236
    o.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="16" fill="#060a16" fill-opacity=".62" stroke="#ffffff" stroke-opacity=".12"/>')

    window = days[-90:] if len(days) >= 90 else days
    nw = max(len(window), 1)
    sum_w = sum(day["contributionCount"] for day in window)
    act_w = sum(1 for day in window if day["contributionCount"] > 0)
    avg_w = sum_w / nw
    mx = max((day["contributionCount"] for day in window), default=0) or 1

    o.append(f'<text x="{gx + 20}" y="{gy + 26}" {MONO} font-size="12.5" font-weight="600" fill="{ACCENT}">LAST {nw} DAYS · DAILY CONTRIBUTIONS &amp; STREAK GRAPH</text>')
    o.append(f'<text x="{gx + gw - 20}" y="{gy + 26}" {MONO} font-size="11.5" fill="#8f9bc4" text-anchor="end">{sum_w:,} contributions · avg {avg_w:.1f}/day · {act_w}/{nw} active days</text>')

    px0, px1 = gx + 48, gx + gw - 24
    py0, py1 = gy + 48, gy + 178
    pw, ph = px1 - px0, py1 - py0
    step = pw / max(nw - 1, 1)
    bw = max(3.5, min(8.0, step * 0.58))

    # Y-axis gridlines
    for frac in (0.0, 0.5, 1.0):
        yy = py1 - frac * ph
        val = round(mx * frac)
        o.append(f'<line x1="{px0}" y1="{yy:.1f}" x2="{px1}" y2="{yy:.1f}" stroke="#ffffff" stroke-opacity=".08" stroke-dasharray="3 4"/>')
        o.append(f'<text x="{px0 - 10}" y="{yy + 4:.1f}" {MONO} font-size="10.5" fill="#6d7190" text-anchor="end">{val}</text>')

    # Daily bars + polyline points
    pts = []
    peak_i = max(range(nw), key=lambda i: window[i]["contributionCount"]) if window else 0
    for i, day in enumerate(window):
        cnt = day["contributionCount"]
        cx = px0 + i * step
        bh = (cnt / mx) * ph if cnt > 0 else 2.0
        cy = py1 - bh
        pts.append((cx, cy, cnt, day["date"]))
        if cnt > 0:
            beg = 0.4 + i * 0.008
            o.append(
                f'<rect x="{cx - bw / 2:.1f}" y="{py1:.1f}" width="{bw:.1f}" height="0" rx="2" fill="url(#bar)">'
                f'<animate attributeName="y" from="{py1:.1f}" to="{cy:.1f}" begin="{beg:.2f}s" dur=".45s" fill="freeze"/>'
                f'<animate attributeName="height" from="0" to="{bh:.1f}" begin="{beg:.2f}s" dur=".45s" fill="freeze"/>'
                '</rect>'
            )
        else:
            o.append(f'<rect x="{cx - bw / 2:.1f}" y="{py1 - 2:.1f}" width="{bw:.1f}" height="2" rx="1" fill="#ffffff" fill-opacity=".14"/>')

    # Smooth line + area under line
    if len(pts) >= 2:
        line_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y, _, _ in pts)
        area_d = f"{line_d} L {pts[-1][0]:.1f} {py1:.1f} L {pts[0][0]:.1f} {py1:.1f} Z"
        # Approximate total path length for draw animation
        plen = sum(math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts))) + 10
        o.append(
            f'<path d="{area_d}" fill="url(#area)" opacity="0">'
            f'<animate attributeName="opacity" from="0" to="1" begin="0.8s" dur=".8s" fill="freeze"/></path>'
        )
        o.append(
            f'<path d="{line_d}" fill="none" stroke="{ACCENT}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" '
            f'stroke-dasharray="{plen:.1f}" stroke-dashoffset="{plen:.1f}">'
            f'<animate attributeName="stroke-dashoffset" from="{plen:.1f}" to="0" begin="0.55s" dur="1.2s" fill="freeze"/></path>'
        )

    # Peak day marker & Today marker on graph
    if window and window[peak_i]["contributionCount"] > 0:
        px, py, pcnt, pdate = pts[peak_i]
        anchor = "end" if px > px0 + pw * 0.72 else "start"
        tx = px - 8 if anchor == "end" else px + 8
        o.append(
            appear(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#ffffff" stroke="{ACCENT}" stroke-width="2"/>'
                f'<text x="{tx:.1f}" y="{max(py - 8, py0 + 10):.1f}" {MONO} font-size="10.5" fill="#ffffff" text-anchor="{anchor}">peak: {pcnt} ({fmt_short(pdate)})</text>',
                1.5,
                4,
            )
        )

    # Daily Streak Ribbon below baseline (y = py1 + 12)
    ry = py1 + 12
    o.append(f'<text x="{px0 - 10}" y="{ry + 6}" {MONO} font-size="9.5" fill="#6d7190" text-anchor="end">streak</text>')
    i = 0
    while i < nw:
        if window[i]["contributionCount"] > 0:
            j = i
            while j + 1 < nw and window[j + 1]["contributionCount"] > 0:
                j += 1
            rx0 = px0 + i * step - bw / 2
            rx1 = px0 + j * step + bw / 2
            is_live = j >= nw - 2 and st["cur"] > 0
            col = ACCENT if is_live else "#8b6cff"
            o.append(f'<rect x="{rx0:.1f}" y="{ry}" width="{max(rx1 - rx0, 4):.1f}" height="6" rx="3" fill="{col}" fill-opacity="{0.95 if is_live else 0.68}"/>')
            i = j + 1
        else:
            cx = px0 + i * step
            o.append(f'<circle cx="{cx:.1f}" cy="{ry + 3}" r="1.4" fill="#ffffff" fill-opacity=".18"/>')
            i += 1

    # X-axis date labels (6 ticks across window)
    if nw > 1:
        tick_idxs = sorted({round(k * (nw - 1) / 5) for k in range(6)})
        for idx in tick_idxs:
            tx = px0 + idx * step
            anc = "start" if idx == 0 else "end" if idx == nw - 1 else "middle"
            o.append(f'<text x="{tx:.1f}" y="{gy + gh - 14}" {MONO} font-size="10.5" fill="#8f9bc4" text-anchor="{anc}">{fmt_short(window[idx]["date"])}</text>')

    o.append(f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="1.5"/>')
    o.append("</svg>")
    return "".join(o)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        ACCENT = args[i + 1]
        del args[i:i + 2]
    login, out = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(fetch(login, token)))
    print(f"wrote {out}")
