"""Draws five data-driven animated SVGs in profile/ from a single GitHub GraphQL fetch:
  - profile/domains.svg       (AI, ML, Analytics, Full-Stack domain breakdown)
  - profile/rhythm.svg        (Mon-Sun coding rhythm & consistency stats)
  - profile/velocity.svg      (12-month monthly bars + cumulative growth curve)
  - profile/recent-ships.svg  (4 most recently pushed repositories)
  - profile/constellation.svg (Top repositories neural constellation graph)

Standard library only.
Usage: GITHUB_TOKEN=... python3 scripts/visuals.py <github-user> <output-dir> [--accent "#00d4ff"]
"""
import datetime as dt
import html
import json
import math
import os
import sys
import textwrap
import urllib.request

from city import appear, countup

ACCENT = "#00d4ff"
CYAN, VIOLET, ORANGE, GREEN = "#3de0ff", "#8b6cff", "#ff7a45", "#3ddc84"
FONT = 'font-family="Segoe UI,Helvetica,Arial,sans-serif"'
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    login
    name
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}, after: $after) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        description
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name color }
        repositoryTopics(first: 8) { nodes { topic { name } } }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday date } }
      }
    }
  }
}
"""


def esc(s):
    return html.escape(str(s), quote=True)


def trunc(s, n):
    s = str(s or "")
    return s if len(s) <= n else s[: max(1, n - 3)] + "..."


def fetch_rich(login, token):
    repos, after, user = [], None, None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": login, "after": after}}).encode()
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=body,
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-visuals"},
        )
        data = json.load(urllib.request.urlopen(req, timeout=60))
        if data.get("errors"):
            raise SystemExit(f"GitHub API error: {data['errors']}")
        user = data["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    cc = user["contributionsCollection"]
    return {
        "login": user["login"],
        "name": user["name"] or user["login"],
        "repos": repos,
        "weeks": cc["contributionCalendar"]["weeks"],
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
    }


def frame(W, H, title, sub, body, label):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">'
        '<defs>'
        '<linearGradient id="vbg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#161c4e"/><stop offset=".55" stop-color="#0b1030"/><stop offset="1" stop-color="#060a16"/>'
        '</linearGradient>'
        '<pattern id="vpd" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#ffffff" fill-opacity=".06"/></pattern>'
        '</defs>'
        f'<rect width="{W}" height="{H}" rx="18" fill="url(#vbg)"/>'
        f'<rect width="{W}" height="{H}" rx="18" fill="url(#vpd)"/>'
        f'<text x="34" y="42" {MONO} font-size="15" font-weight="600" fill="{ACCENT}">{esc(title)}</text>'
        f'<text x="{W - 34}" y="42" {MONO} font-size="12" fill="#8f9bc4" text-anchor="end">{esc(sub)}</text>'
        f'{body}'
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="1.5"/>'
        '</svg>'
    )


def classify_repo(r):
    name = (r.get("name") or "").lower()
    desc = (r.get("description") or "").lower()
    topics = " ".join(t["topic"]["name"].lower() for t in (r.get("repositoryTopics") or {}).get("nodes", []))
    lang = ((r.get("primaryLanguage") or {}).get("name") or "").lower()
    text = f"{name} {desc} {topics}"

    if any(k in text for k in ("agent", "llm", "rag", "ai-tool", "assistant", "triage", "1000-ai")):
        return "AI Agents & LLMs"
    if any(k in text for k in ("machine_learning", "machine-learning", "ml", "deep learning", "neural", "tumor", "aerial", "opencv", "cv", "nlp", "sentiment", "prediction", "campaign", "covid", "fake-news", "retention", "emipredict", "house-prize", "rainfall", "resume-screening")):
        return "Machine Learning & DL"
    if any(k in text for k in ("analytics", "dashboard", "excel", "power bi", "powerbi", "eda", "dataset", "datacraft", "skillsync", "behaviour", "analysis", "data-science")):
        return "Data Analytics & BI"
    if lang in ("typescript", "javascript", "html", "php", "css") or any(k in text for k in ("website", "app", "blog", "calculator", "commerce", "game", "tic-tac", "whack")):
        return "Full-Stack & Web"
    return "Machine Learning & DL"


def render_domains(d):
    W, H = 1200, 356
    login_lower = d["login"].lower()
    projects = [r for r in d["repos"] if (r.get("name") or "").lower() != login_lower]
    buckets = {
        "AI Agents & LLMs": {"color": ACCENT, "repos": []},
        "Machine Learning & DL": {"color": CYAN, "repos": []},
        "Data Analytics & BI": {"color": VIOLET, "repos": []},
        "Full-Stack & Web": {"color": ORANGE, "repos": []},
    }
    for r in projects:
        buckets[classify_repo(r)]["repos"].append(r)

    total = max(len(projects), 1)
    max_cnt = max((len(v["repos"]) for v in buckets.values()), default=1) or 1
    ordered = sorted(buckets.items(), key=lambda kv: len(kv[1]["repos"]), reverse=True)

    parts = []
    y0, rh, gap = 68, 60, 10
    bar_x, bar_max_w = 340, 560
    for idx, (label, info) in enumerate(ordered):
        y = y0 + idx * (rh + gap)
        cnt = len(info["repos"])
        stars = sum(r.get("stargazerCount", 0) for r in info["repos"])
        pct = cnt / total * 100
        bw = max(8.0, (cnt / max_cnt) * bar_max_w) if cnt > 0 else 4.0
        col = info["color"]
        examples = ", ".join(trunc(r["name"], 24) for r in sorted(info["repos"], key=lambda x: x.get("stargazerCount", 0), reverse=True)[:2]) or "—"
        examples = trunc(examples, 44)

        row = (
            f'<rect x="34" y="{y}" width="{W - 68}" height="{rh}" rx="12" fill="#ffffff" fill-opacity=".04" stroke="#ffffff" stroke-opacity=".09"/>'
            f'<circle cx="58" cy="{y + 23}" r="5.5" fill="{col}"/>'
            f'<text x="74" y="{y + 28}" {FONT} font-size="16" font-weight="700" fill="#ffffff">{esc(label)}</text>'
            f'<text x="74" y="{y + 47}" {MONO} font-size="11" fill="#8f9bc4">{esc(examples)}</text>'
            f'<rect x="{bar_x}" y="{y + 21}" width="{bar_max_w}" height="18" rx="9" fill="#ffffff" fill-opacity=".08"/>'
            f'<rect x="{bar_x}" y="{y + 21}" width="0" height="18" rx="9" fill="{col}" fill-opacity=".88">'
            f'<animate attributeName="width" from="0" to="{bw:.1f}" begin="{0.2 + idx * 0.12:.2f}s" dur=".7s" fill="freeze"/>'
            '</rect>'
            f'<text x="{W - 56}" y="{y + 28}" {FONT} font-size="16" font-weight="700" fill="{col}" text-anchor="end">{cnt} repos ({pct:.0f}%)</text>'
            f'<text x="{W - 56}" y="{y + 47}" {MONO} font-size="11" fill="#8f9bc4" text-anchor="end">{stars} stars</text>'
        )
        parts.append(appear(row, 0.1 + idx * 0.1, 8))

    return frame(W, H, "~/domains", f"{len(projects)} public non-fork repos classified", "".join(parts), "Repository domain breakdown")


def render_rhythm(d):
    W, H = 1200, 356
    days = [day for w in d["weeks"] for day in w["contributionDays"]]
    # GitHub contributionCalendar weekday: 0=Sun..6=Sat
    sun_to_sat = [0] * 7
    for day in days:
        sun_to_sat[day["weekday"]] += day["contributionCount"]
    # Reorder Mon(1)..Sat(6), Sun(0)
    order = [(1, "Mon"), (2, "Tue"), (3, "Wed"), (4, "Thu"), (5, "Fri"), (6, "Sat"), (0, "Sun")]
    vals = [(lbl, sun_to_sat[idx]) for idx, lbl in order]
    mx = max((v for _, v in vals), default=0) or 1
    peak_lbl, peak_val = max(vals, key=lambda kv: kv[1])

    # Left: 7 weekday vertical bars
    parts = [
        f'<rect x="34" y="64" width="636" height="266" rx="16" fill="#060a16" fill-opacity=".62" stroke="#ffffff" stroke-opacity=".11"/>',
        f'<text x="56" y="92" {MONO} font-size="12.5" font-weight="600" fill="{ACCENT}">WEEKDAY ACTIVITY (12M)</text>',
        f'<text x="648" y="92" {MONO} font-size="11.5" fill="#8f9bc4" text-anchor="end">peak: {peak_lbl} ({peak_val:,})</text>',
    ]
    bx0, by_base, max_bh, bw, gap = 82, 286, 155, 48, 34
    for i, (lbl, val) in enumerate(vals):
        x = bx0 + i * (bw + gap)
        bh = max(4.0, (val / mx) * max_bh) if val > 0 else 3.0
        y = by_base - bh
        is_peak = lbl == peak_lbl and val > 0
        col = ACCENT if is_peak else (CYAN if i < 5 else VIOLET)
        parts.append(
            f'<rect x="{x}" y="{by_base - max_bh}" width="{bw}" height="{max_bh}" rx="8" fill="#ffffff" fill-opacity=".04"/>'
            f'<rect x="{x}" y="{by_base}" width="{bw}" height="0" rx="8" fill="{col}" fill-opacity="{0.95 if is_peak else 0.72}">'
            f'<animate attributeName="y" from="{by_base}" to="{y:.1f}" begin="{0.2 + i * 0.08:.2f}s" dur=".6s" fill="freeze"/>'
            f'<animate attributeName="height" from="0" to="{bh:.1f}" begin="{0.2 + i * 0.08:.2f}s" dur=".6s" fill="freeze"/>'
            '</rect>'
            f'<text x="{x + bw / 2}" y="{y - 8:.1f}" {MONO} font-size="11" fill="#e8e8ef" text-anchor="middle">{val:,}</text>'
            f'<text x="{x + bw / 2}" y="{by_base + 22}" {MONO} font-size="12" fill="{ACCENT if is_peak else "#9aa0c4"}" text-anchor="middle">{lbl}</text>'
        )

    # Right: 2x2 consistency tiles
    wkday_sum = sum(v for lbl, v in vals[:5])
    wkend_sum = sum(v for lbl, v in vals[5:])
    tot = max(wkday_sum + wkend_sum, 1)
    active_days = sum(1 for day in days if day["contributionCount"] > 0)
    avg_active = d["total"] / max(active_days, 1)
    week_sums = [(sum(day["contributionCount"] for day in w["contributionDays"]), w["contributionDays"][0]["date"] if w["contributionDays"] else "") for w in d["weeks"]]
    best_wk_sum, best_wk_date = max(week_sums, key=lambda kv: kv[0]) if week_sums else (0, "")
    active_wks = sum(1 for s, _ in week_sums if s > 0)

    tiles = [
        ("WEEKDAY SHARE", f"{wkday_sum / tot * 100:.0f}%", f"{wkday_sum:,} Mon–Fri", ACCENT),
        ("WEEKEND SHARE", f"{wkend_sum / tot * 100:.0f}%", f"{wkend_sum:,} Sat–Sun", VIOLET),
        ("BEST WEEK", f"{best_wk_sum:,}", f"week of {best_wk_date}" if best_wk_date else "—", CYAN),
        ("ACTIVE PACE", f"{avg_active:.1f}/d", f"{active_wks}/{len(week_sums)} active weeks", GREEN),
    ]
    tx0, ty0, tw, th, tgap = 694, 64, 228, 125, 16
    for idx, (lbl, big, sub, col) in enumerate(tiles):
        x = tx0 + (idx % 2) * (tw + tgap)
        y = ty0 + (idx // 2) * (th + tgap)
        tile = (
            f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="16" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".11"/>'
            f'<text x="{x + 18}" y="{y + 28}" {MONO} font-size="11.5" fill="#9aa0c4">{lbl}</text>'
            f'<text x="{x + 18}" y="{y + 78}" {FONT} font-size="34" font-weight="800" fill="{col}">{big}</text>'
            f'<text x="{x + 18}" y="{y + 106}" {MONO} font-size="11" fill="#8f9bc4">{esc(sub)}</text>'
        )
        parts.append(appear(tile, 0.2 + idx * 0.1, 10))

    return frame(W, H, "~/rhythm", f"weekly cadence · peak on {peak_lbl}", "".join(parts), "Weekly coding rhythm")


def render_velocity(d):
    W, H = 1200, 360
    days = [day for w in d["weeks"] for day in w["contributionDays"]]
    monthly = {}
    for day in days:
        ym = day["date"][:7]
        monthly[ym] = monthly.get(ym, 0) + day["contributionCount"]
    items = sorted(monthly.items())[-12:]
    nm = max(len(items), 1)
    mx = max((v for _, v in items), default=0) or 1
    cum_vals = []
    run = 0
    for _, v in items:
        run += v
        cum_vals.append(run)
    cum_max = max(cum_vals[-1] if cum_vals else 1, 1)

    peak_m, peak_v = max(items, key=lambda kv: kv[1]) if items else ("—", 0)
    peak_lbl = dt.date.fromisoformat(peak_m + "-01").strftime("%b %Y") if peak_m != "—" else "—"

    parts = [
        f'<rect x="34" y="64" width="1132" height="270" rx="16" fill="#060a16" fill-opacity=".62" stroke="#ffffff" stroke-opacity=".11"/>',
        f'<text x="56" y="92" {MONO} font-size="12.5" font-weight="600" fill="{ACCENT}">MONTHLY CONTRIBUTIONS (BARS) &amp; CUMULATIVE CURVE (GREEN)</text>',
        f'<text x="1144" y="92" {MONO} font-size="11.5" fill="#8f9bc4" text-anchor="end">peak month: {peak_lbl} ({peak_v:,})</text>',
    ]

    px0, px1, py0, py1 = 88, 1112, 118, 288
    pw, ph = px1 - px0, py1 - py0
    step = pw / max(nm - 1, 1)
    bw = min(46.0, step * 0.54)

    for frac in (0.0, 0.5, 1.0):
        yy = py1 - frac * ph
        parts.append(f'<line x1="{px0 - 16}" y1="{yy:.1f}" x2="{px1 + 16}" y2="{yy:.1f}" stroke="#ffffff" stroke-opacity=".08" stroke-dasharray="3 4"/>')
        parts.append(f'<text x="{px0 - 24}" y="{yy + 4:.1f}" {MONO} font-size="10.5" fill="#6d7190" text-anchor="end">{round(mx * frac):,}</text>')

    curve_pts = []
    for i, (ym, val) in enumerate(items):
        cx = px0 + i * step
        bh = max(3.0, (val / mx) * ph) if val > 0 else 2.0
        cy = py1 - bh
        lbl = dt.date.fromisoformat(ym + "-01").strftime("%b")
        is_peak = ym == peak_m and val > 0
        col = ACCENT if is_peak else CYAN
        parts.append(
            f'<rect x="{cx - bw / 2:.1f}" y="{py1}" width="{bw:.1f}" height="0" rx="6" fill="{col}" fill-opacity="{0.92 if is_peak else 0.45}">'
            f'<animate attributeName="y" from="{py1}" to="{cy:.1f}" begin="{0.2 + i * 0.06:.2f}s" dur=".55s" fill="freeze"/>'
            f'<animate attributeName="height" from="0" to="{bh:.1f}" begin="{0.2 + i * 0.06:.2f}s" dur=".55s" fill="freeze"/>'
            '</rect>'
            f'<text x="{cx:.1f}" y="{cy - 7:.1f}" {MONO} font-size="10" fill="#c9cde6" text-anchor="middle">{val}</text>'
            f'<text x="{cx:.1f}" y="{py1 + 22}" {MONO} font-size="11.5" fill="{ACCENT if is_peak else "#8f9bc4"}" text-anchor="middle">{lbl}</text>'
        )
        cum_y = py1 - (cum_vals[i] / cum_max) * ph
        curve_pts.append((cx, cum_y))

    if len(curve_pts) >= 2:
        path_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in curve_pts)
        plen = sum(math.hypot(curve_pts[i][0] - curve_pts[i - 1][0], curve_pts[i][1] - curve_pts[i - 1][1]) for i in range(1, len(curve_pts))) + 10
        parts.append(
            f'<path d="{path_d}" fill="none" stroke="{GREEN}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-dasharray="{plen:.1f}" stroke-dashoffset="{plen:.1f}">'
            f'<animate attributeName="stroke-dashoffset" from="{plen:.1f}" to="0" begin="0.45s" dur="1.1s" fill="freeze"/></path>'
        )
        for x, y in curve_pts:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{GREEN}" stroke="#060a16" stroke-width="1.5"/>')

    return frame(W, H, "~/velocity", f"{cum_max:,} cumulative contributions across {nm} months", "".join(parts), "12-month contribution velocity")


def render_recent_ships(d):
    W, H = 1200, 344
    login_lower = d["login"].lower()
    recent = [r for r in d["repos"] if (r.get("name") or "").lower() != login_lower][:4]
    today = dt.date.today()

    parts = []
    cw, ch, gap = 556, 120, 20
    for idx, r in enumerate(recent):
        x = 34 + (idx % 2) * (cw + gap)
        y = 68 + (idx // 2) * (ch + gap)
        col = [ACCENT, CYAN, VIOLET, ORANGE][idx % 4]
        name = trunc(r["name"], 30)
        desc = textwrap.shorten(r.get("description") or "Active repository on GitHub.", 66, placeholder="...")
        lang = (r.get("primaryLanguage") or {}).get("name") or "Code"
        lcol = (r.get("primaryLanguage") or {}).get("color") or "#8b949e"
        pushed = r.get("pushedAt", "")[:10]
        ago_txt = "recent"
        if pushed:
            delta = max(0, (today - dt.date.fromisoformat(pushed)).days)
            ago_txt = "today" if delta == 0 else ("1d ago" if delta == 1 else f"{delta}d ago")

        card = (
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="15" fill="#ffffff" fill-opacity=".05" stroke="#ffffff" stroke-opacity=".12"/>'
            f'<rect x="{x}" y="{y + 18}" width="3.5" height="{ch - 36}" rx="2" fill="{col}"/>'
            f'<text x="{x + 20}" y="{y + 34}" {FONT} font-size="18.5" font-weight="700" fill="#ffffff">{esc(name)}</text>'
            f'<rect x="{x + cw - 92}" y="{y + 16}" width="74" height="24" rx="12" fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".4"/>'
            f'<text x="{x + cw - 55}" y="{y + 32}" {MONO} font-size="11" fill="{col}" text-anchor="middle">{ago_txt}</text>'
            f'<text x="{x + 20}" y="{y + 64}" {FONT} font-size="13.5" fill="#b4b8d0">{esc(desc)}</text>'
            f'<circle cx="{x + 26}" cy="{y + 96}" r="5.5" fill="{lcol}"/>'
            f'<text x="{x + 38}" y="{y + 101}" {MONO} font-size="12" fill="#d0d4e6">{esc(lang)}</text>'
            f'<text x="{x + cw - 20}" y="{y + 101}" {MONO} font-size="12" fill="#9aa0c4" text-anchor="end">★ {r.get("stargazerCount", 0)}  ·  forks {r.get("forkCount", 0)}</text>'
        )
        parts.append(appear(card, 0.15 + idx * 0.1, 8))

    return frame(W, H, "~/recent-ships", "latest pushed public repositories", "".join(parts), "Recently active repositories")


def render_constellation(d):
    W, H = 1200, 488
    login_lower = d["login"].lower()
    pool = [r for r in d["repos"] if (r.get("name") or "").lower() != login_lower]
    top = sorted(pool, key=lambda r: (r.get("stargazerCount", 0), r.get("pushedAt", "")), reverse=True)[:12]

    cx0, cy0 = 600, 244
    inner = top[:4]
    outer = top[4:12]

    # Deterministic positions on two balanced ellipses so labels stay separated
    inner_pos = [(440, 185), (760, 185), (440, 305), (760, 305)]
    outer_angles = [-155, -112, -68, -25, 25, 68, 112, 155]
    outer_pos = [(cx0 + 425 * math.cos(math.radians(a)), cy0 + 154 * math.sin(math.radians(a))) for a in outer_angles]

    parts = [
        '<defs><radialGradient id="hubg"><stop offset="0" stop-color="#00d4ff" stop-opacity=".42"/><stop offset="1" stop-color="#00d4ff" stop-opacity="0"/></radialGradient></defs>',
        f'<circle cx="{cx0}" cy="{cy0}" r="120" fill="url(#hubg)"/>',
    ]

    # Edges + signal pulses from center -> inner and inner -> outer
    for idx, (nx, ny) in enumerate(inner_pos[:len(inner)]):
        pd = f"M {cx0} {cy0} L {nx} {ny}"
        parts.append(f'<path d="{pd}" stroke="{ACCENT}" stroke-opacity=".35" stroke-width="1.6"/>')
        parts.append(f'<circle r="3" fill="{ACCENT}"><animateMotion path="{pd}" dur="{2.4 + idx * 0.3:.1f}s" repeatCount="indefinite"/></circle>')

    for idx, (ox, oy) in enumerate(outer_pos[:len(outer)]):
        if inner_pos:
            ix, iy = min(inner_pos[:len(inner)], key=lambda p: math.hypot(p[0] - ox, p[1] - oy))
        else:
            ix, iy = cx0, cy0
        pd = f"M {ix} {iy} L {ox:.1f} {oy:.1f}"
        parts.append(f'<path d="{pd}" stroke="{VIOLET}" stroke-opacity=".3" stroke-width="1.2" stroke-dasharray="3 4"/>')
        parts.append(f'<circle r="2.4" fill="{CYAN}"><animateMotion path="{pd}" dur="{2.8 + (idx % 4) * 0.4:.1f}s" begin="{idx * 0.25:.2f}s" repeatCount="indefinite"/></circle>')

    # Center hub
    hub_lbl = trunc(f"@{d['login']}", 20)
    hub_fs = 9.5 if len(hub_lbl) > 15 else 11
    parts.append(
        f'<circle cx="{cx0}" cy="{cy0}" r="46" fill="#0b1030" stroke="{ACCENT}" stroke-width="2.5"/>'
        f'<text x="{cx0}" y="{cy0 - 2}" {MONO} font-size="{hub_fs}" font-weight="700" fill="{ACCENT}" text-anchor="middle">{esc(hub_lbl)}</text>'
        f'<text x="{cx0}" y="{cy0 + 15}" {MONO} font-size="10" fill="#9aa0c4" text-anchor="middle">{len(pool)} repos</text>'
    )

    # Repo nodes
    nodes = list(zip(inner, inner_pos)) + list(zip(outer, outer_pos))
    seen_langs = {}
    for idx, (r, (nx, ny)) in enumerate(nodes):
        stars = r.get("stargazerCount", 0)
        lang = (r.get("primaryLanguage") or {}).get("name") or "Code"
        lcol = (r.get("primaryLanguage") or {}).get("color") or ACCENT
        seen_langs[lang] = lcol
        rad = min(14, 7 + stars * 1.6)
        short = trunc(r["name"], 22)
        dy_lbl = -rad - 8 if ny <= cy0 else rad + 16
        parts.append(
            f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{rad + 5:.1f}" fill="{lcol}" fill-opacity=".16"/>'
            f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{rad:.1f}" fill="{lcol}" stroke="#ffffff" stroke-opacity=".45" stroke-width="1.2">'
            f'<animate attributeName="r" values="{rad:.1f};{rad + 1.5:.1f};{rad:.1f}" dur="3.2s" begin="{idx * 0.25:.2f}s" repeatCount="indefinite"/>'
            '</circle>'
            f'<text x="{nx:.1f}" y="{ny + dy_lbl:.1f}" {MONO} font-size="11" fill="#e8e8ef" text-anchor="middle">{esc(short)} ★{stars}</text>'
        )

    # Legend at bottom
    lx = 34
    for lang, lcol in list(seen_langs.items())[:6]:
        parts.append(f'<circle cx="{lx + 6}" cy="{H - 24}" r="5" fill="{lcol}"/><text x="{lx + 16}" y="{H - 20}" {MONO} font-size="11" fill="#9aa0c4">{esc(lang)}</text>')
        lx += 28 + len(lang) * 7.5

    return frame(W, H, "~/constellation", f"top {len(nodes)} repos · node size = stars", "".join(parts), "Repository constellation network")


def main():
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        globals()["ACCENT"] = args[i + 1]
        del args[i:i + 2]
    login, out_dir = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    os.makedirs(out_dir, exist_ok=True)
    d = fetch_rich(login, token)
    outputs = {
        "domains.svg": render_domains(d),
        "rhythm.svg": render_rhythm(d),
        "velocity.svg": render_velocity(d),
        "recent-ships.svg": render_recent_ships(d),
        "constellation.svg": render_constellation(d),
    }
    for fname, svg in outputs.items():
        path = os.path.join(out_dir, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
