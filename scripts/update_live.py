"""Updates live profile telemetry in README.md and assets/studio/ SVG cards.

Standard library only so GitHub Actions runs in seconds with zero pip installs.
"""
import base64
import datetime as dt
import json
import math
import os
import re
import urllib.request
from html import escape
from pathlib import Path

USERNAME = "DawnBreaker207"
EXCLUDED_REPOS = {"DawnBreaker207", "dawn"}
PINNED_REPOS = ["PC-Retail", "CinePlex"]
MARKUP_LANGS = {"HTML", "CSS", "SCSS", "Less", "TeX"}
LANG_COLORS = {
    "Java": "#b07219",
    "TypeScript": "#3178c6",
    "Go": "#00ADD8",
    "Python": "#3572A5",
    "JavaScript": "#f1e05a",
}

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
OUT_DIR = ROOT / "assets" / "studio"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

THEMES = {
    "dark": {
        "panel": "#161B22",
        "tile": "#0D1117",
        "term": "#1C2128",
        "border": "#30363D",
        "violet_border": "#6366F1",
        "cyan_border": "#3B82F6",
        "track": "#21262D",
        "ink": "#F0F6FC",
        "muted": "#9AA5CE",
        "dim": "#8B949E",
        "amber": "#FF9E64",
        "blue": "#7AA2F7",
        "cyan": "#7DCFFF",
        "green": "#9ECE6A",
        "purple": "#BB9AF7",
        "pink": "#F7768E",
        "pl1_bg": "#242936",
        "pl2_bg": "#3B82F6",
        "pl3_bg": "#D97757",
        "pl_ink": "#FFFFFF",
    },
    "light": {
        "panel": "#F8FAFC",
        "tile": "#FFFFFF",
        "term": "#F1F5F9",
        "border": "#CBD5E1",
        "violet_border": "#6366F1",
        "cyan_border": "#2563EB",
        "track": "#E2E8F0",
        "ink": "#0F172A",
        "muted": "#475569",
        "dim": "#64748B",
        "amber": "#EA580C",
        "blue": "#2563EB",
        "cyan": "#0284C7",
        "green": "#15803D",
        "purple": "#7C3AED",
        "pink": "#E11D48",
        "pl1_bg": "#334155",
        "pl2_bg": "#2563EB",
        "pl3_bg": "#EA580C",
        "pl_ink": "#FFFFFF",
    },
}


def api_get(url: str):
    headers = {
        "User-Agent": "DawnBreaker207-live-updater",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_avatar_b64(url: str, size: int = 96) -> str:
    if not url:
        return ""
    sep = "&" if "?" in url else "?"
    target = f"{url}{sep}s={size}"
    try:
        req = urllib.request.Request(target, headers={"User-Agent": "DawnBreaker207-live-updater"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            ctype = resp.headers.get_content_type() or "image/png"
            data = base64.b64encode(resp.read()).decode("ascii")
            return f"data:{ctype};base64,{data}"
    except Exception:
        return ""


def fetch_active_days(user: str) -> int:
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "DawnBreaker207-live-updater"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8")
    levels = re.findall(r'data-level="([0-4])"', html)
    return sum(1 for lv in levels if lv != "0")


def fetch_language_breakdown(repos: list[dict]) -> list[tuple[str, float]]:
    totals: dict[str, int] = {}
    for repo in repos:
        if repo.get("fork") or repo.get("name") in EXCLUDED_REPOS:
            continue
        langs_url = repo.get("languages_url")
        if not langs_url:
            continue
        try:
            lang_map = api_get(langs_url)
        except Exception:
            continue
        for lang, size in lang_map.items():
            if lang in MARKUP_LANGS or not size:
                continue
            totals[lang] = totals.get(lang, 0) + int(size)
    grand = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:5]
    return [(lang, (val / grand) * 100.0) for lang, val in ranked]


def compute_uptime(created_at: str) -> str:
    try:
        start = dt.datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        now = dt.datetime.now(dt.timezone.utc)
        days_total = (now - start).days
        years = days_total // 365
        rem = days_total % 365
        months = rem // 30
        days = rem % 30
        return f"{years} years, {months} months, {days} days"
    except Exception:
        return "Active Engineer"


def make_bar(pct: float, width: int = 22) -> str:
    filled = int(round((pct / 100.0) * width))
    filled = max(1, min(width, filled))
    return "█" * filled + "░" * (width - filled)


def wrap_lines(text_str: str, max_chars: int = 58, max_lines: int = 2) -> list[str]:
    words = (text_str or "Open-source engineering project.").split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len(" ".join(words)) > len(" ".join(lines)):
        lines[-1] = lines[-1][: max_chars - 1].rstrip() + "…"
    return lines


def render_neofetch_card(t: dict, mode: str, avatar_uri: str, uptime: str, public_repos: int, active_days: int, followers: int, top_repos: list[dict], today_utc: str) -> str:
    clip_id = f"avClip_{mode}"
    avatar_el = (
        f'<image href="{avatar_uri}" x="28" y="28" width="340" height="340" preserveAspectRatio="xMidYMid slice" clip-path="url(#{clip_id})"/>'
        if avatar_uri
        else f'<rect x="28" y="28" width="340" height="340" rx="16" fill="{t["term"]}"/>'
    )

    kv_rows = [
        ("OS:", "Windows, Linux, Docker"),
        ("Host:", "Vietnam"),
        ("Uptime:", uptime),
        ("Lang:", "Java (21/25), TypeScript, Go 1.24, SQL"),
        ("GitHub:", f"{public_repos} repos · {active_days} active days (1y) · {followers} followers"),
    ]
    kv_svg = "".join(
        f'<text x="424" y="{94 + i * 26}" font-family="{FONT_MONO}" font-size="14.5" font-weight="700" fill="{t["amber"]}">{escape(k)}</text>'
        f'<text x="504" y="{94 + i * 26}" font-family="{FONT_MONO}" font-size="14.5" fill="{t["ink"]}">{escape(v)}</text>'
        for i, (k, v) in enumerate(kv_rows)
    )

    repo_svg = "".join(
        f'<text x="424" y="{256 + i * 22}" font-family="{FONT_MONO}" font-size="14" fill="{t["ink"]}">{escape(r.get("name", ""))}</text>'
        f'<text x="1310" y="{256 + i * 22}" text-anchor="end" font-family="{FONT_MONO}" font-size="13.5" fill="{t["muted"]}">{escape(r.get("language") or "Code")}</text>'
        f'<text x="1464" y="{256 + i * 22}" text-anchor="end" font-family="{FONT_MONO}" font-size="13.5" fill="{t["dim"]}">{escape((r.get("pushed_at") or "")[:10])}</text>'
        for i, r in enumerate(top_repos[:4])
    )

    swatches = [t["tile"], t["pink"], t["green"], t["amber"], t["blue"], t["purple"], t["cyan"], t["ink"]]
    swatch_svg = "".join(
        f'<rect x="{424 + i * 22}" y="346" width="16" height="10" rx="2" fill="{col}"/>'
        for i, col in enumerate(swatches)
    )

    # Powerline segments at bottom: gh -> ~/ -> DawnBreaker207
    py, ph = 394, 34
    pmid = py + ph / 2
    pl = (
        f'<polygon points="28,{py} 92,{py} 106,{pmid} 92,{py + ph} 28,{py + ph}" fill="{t["pl1_bg"]}"/>'
        f'<text x="60" y="{py + 22}" text-anchor="middle" font-family="{FONT_MONO}" font-size="13.5" font-weight="700" fill="{t["pl_ink"]}">gh</text>'
        f'<polygon points="94,{py} 166,{py} 180,{pmid} 166,{py + ph} 94,{py + ph} 108,{pmid}" fill="{t["pl2_bg"]}"/>'
        f'<text x="134" y="{py + 22}" text-anchor="middle" font-family="{FONT_MONO}" font-size="13.5" font-weight="700" fill="{t["pl_ink"]}">~/</text>'
        f'<polygon points="168,{py} 352,{py} 366,{pmid} 352,{py + ph} 168,{py + ph} 182,{pmid}" fill="{t["pl3_bg"]}"/>'
        f'<text x="264" y="{py + 22}" text-anchor="middle" font-family="{FONT_MONO}" font-size="13.5" font-weight="700" fill="{t["pl_ink"]}">{USERNAME}</text>'
        f'<rect x="1292" y="{py}" width="200" height="{ph}" rx="17" fill="{t["tile"]}" stroke="{t["border"]}" stroke-width="1.2"/>'
        f'<text x="1392" y="{py + 22}" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" font-weight="600" fill="{t["muted"]}">{escape(today_utc)}</text>'
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1520 452" role="img" aria-label="Neofetch profile card for {USERNAME}">\n'
        f'  <defs><clipPath id="{clip_id}"><rect x="28" y="28" width="340" height="340" rx="16"/></clipPath></defs>\n'
        f'  <rect x="1" y="1" width="1518" height="450" rx="18" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>\n'
        f'  {avatar_el}\n'
        f'  <rect x="28" y="28" width="340" height="340" rx="16" fill="none" stroke="{t["border"]}" stroke-width="1.5"/>\n'
        f'  <rect x="394" y="28" width="1098" height="340" rx="16" fill="{t["term"]}" stroke="{t["border"]}" stroke-width="1.5"/>\n'
        f'  <text x="943" y="60" text-anchor="middle" font-family="{FONT_MONO}" font-size="16" font-weight="700" fill="{t["ink"]}">&lt; {USERNAME} &gt;</text>\n'
        f'  {kv_svg}\n'
        f'  <text x="943" y="228" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" fill="{t["dim"]}">────────────────── Top Repositories ──────────────────</text>\n'
        f'  {repo_svg}\n'
        f'  {swatch_svg}\n'
        f'  {pl}\n'
        f'</svg>\n'
    )


def render_followers_card(t: dict, mode: str, followers_list: list[dict], total_followers: int) -> str:
    items = followers_list[:10]
    rows = max(1, math.ceil(len(items) / 2))
    row_h = 56
    h = 136 + rows * row_h + 24

    defs = []
    rows_svg = []
    for idx, f in enumerate(items):
        col = 0 if idx < rows else 1
        row_idx = idx if col == 0 else idx - rows
        rx = 52 if col == 0 else 790
        ry = 136 + row_idx * row_h

        login = f.get("login", "")
        b64 = f.get("_b64", "")
        cid = f"flw_{mode}_{idx}"
        defs.append(f'<clipPath id="{cid}"><circle cx="{rx + 66}" cy="{ry + 22}" r="18"/></clipPath>')

        av_svg = (
            f'<image href="{b64}" x="{rx + 48}" y="{ry + 4}" width="36" height="36" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
            if b64
            else f'<circle cx="{rx + 66}" cy="{ry + 22}" r="18" fill="{t["track"]}"/>'
        )
        rows_svg.append(
            f'<text x="{rx}" y="{ry + 27}" font-family="{FONT_MONO}" font-size="13" fill="{t["dim"]}">#{idx + 1}</text>'
            f'{av_svg}'
            f'<circle cx="{rx + 66}" cy="{ry + 22}" r="18" fill="none" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{rx + 100}" y="{ry + 19}" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" fill="{t["blue"]}">{escape(login)}</text>'
            f'<text x="{rx + 100}" y="{ry + 36}" font-family="{FONT_MONO}" font-size="11.5" fill="{t["dim"]}">github.com/{escape(login)}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1520 {h}" role="img" aria-label="Latest followers of @{USERNAME}">\n'
        f'  <defs>{"".join(defs)}</defs>\n'
        f'  <rect x="1" y="1" width="1518" height="{h - 2}" rx="18" fill="{t["panel"]}" stroke="{t["violet_border"]}" stroke-width="1.8" stroke-opacity="0.75"/>\n'
        f'  <text x="760" y="48" text-anchor="middle" font-family="{FONT_SANS}" font-size="24" font-weight="700" fill="{t["blue"]}">Latest Followers of @{USERNAME}</text>\n'
        f'  <text x="760" y="74" text-anchor="middle" font-family="{FONT_MONO}" font-size="13.5" fill="{t["dim"]}">Follow @{USERNAME} to appear on this list!</text>\n'
        f'  <rect x="1316" y="28" width="168" height="32" rx="16" fill="{t["tile"]}" stroke="{t["violet_border"]}" stroke-width="1.2"/>\n'
        f'  <text x="1400" y="49" text-anchor="middle" font-family="{FONT_MONO}" font-size="13.5" font-weight="700" fill="{t["ink"]}">{total_followers} Followers</text>\n'
        f'  <line x1="36" y1="98" x2="1484" y2="98" stroke="{t["border"]}" stroke-width="1"/>\n'
        f'  <text x="52" y="120" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" letter-spacing="1" fill="{t["dim"]}">RECENT FOLLOWERS</text>\n'
        f'  <text x="790" y="120" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" letter-spacing="1" fill="{t["dim"]}">COMMUNITY</text>\n'
        f'  {"".join(rows_svg)}\n'
        f'</svg>\n'
    )


def render_gauges_card(t: dict, active_days: int, langs: list[tuple[str, float]], latest_name: str, latest_date: str, public_repos: int, today_utc: str) -> str:
    r = 44
    circ = 2 * math.pi * r
    arc_total = circ * 0.75  # 270 deg gauge

    l0 = langs[0] if len(langs) > 0 else ("Java", 40.0)
    l1 = langs[1] if len(langs) > 1 else ("TypeScript", 30.0)
    l2 = langs[2] if len(langs) > 2 else ("Go", 15.0)

    gauges = [
        ("ACTIVE DAYS (1Y)", min(100.0, (active_days / 365.0) * 100.0), f"{active_days}d", t["green"]),
        (l0[0].upper(), l0[1], f"{l0[1]:.1f}%", t["blue"]),
        (l1[0].upper(), l1[1], f"{l1[1]:.1f}%", t["amber"]),
        (l2[0].upper(), l2[1], f"{l2[1]:.1f}%", t["cyan"]),
    ]

    gauge_svg = []
    centers = [230, 583, 936, 1290]
    cy = 148
    for cx, (label, pct, disp, col) in zip(centers, gauges):
        fill_len = max(4.0, (min(100.0, pct) / 100.0) * arc_total)
        gauge_svg.append(
            f'<text x="{cx}" y="86" text-anchor="middle" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing="1" fill="{t["dim"]}">{escape(label)}</text>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["track"]}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{arc_total:.1f} {circ:.1f}" transform="rotate(135 {cx} {cy})"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{fill_len:.1f} {circ:.1f}" transform="rotate(135 {cx} {cy})"/>'
            f'<text x="{cx}" y="{cy + 7}" text-anchor="middle" font-family="{FONT_SANS}" font-size="21" font-weight="700" fill="{t["ink"]}">{escape(disp)}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1520 256" role="img" aria-label="Live radial telemetry gauges for {USERNAME}">\n'
        f'  <style>.pulse{{animation:p 2.4s ease-in-out infinite}}@keyframes p{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}'
        f'@media (prefers-reduced-motion:reduce){{.pulse{{animation:none}}}}</style>\n'
        f'  <rect x="1" y="1" width="1518" height="254" rx="18" fill="{t["panel"]}" stroke="{t["cyan_border"]}" stroke-width="1.6" stroke-opacity="0.7"/>\n'
        f'  <text x="760" y="42" text-anchor="middle" font-family="{FONT_SANS}" font-size="22" font-weight="700" fill="{t["blue"]}">Engineering Telemetry</text>\n'
        f'  <rect x="1312" y="20" width="176" height="30" rx="15" fill="{t["tile"]}" stroke="{t["border"]}" stroke-width="1.2"/>\n'
        f'  <circle class="pulse" cx="1332" cy="35" r="4.5" fill="{t["green"]}"/>\n'
        f'  <text x="1346" y="39.5" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t["ink"]}">Online · Active</text>\n'
        f'  <line x1="36" y1="62" x2="1484" y2="62" stroke="{t["border"]}" stroke-width="1"/>\n'
        f'  {"".join(gauge_svg)}\n'
        f'  <line x1="36" y1="212" x2="1484" y2="212" stroke="{t["border"]}" stroke-width="1"/>\n'
        f'  <text x="48" y="236" font-family="{FONT_MONO}" font-size="12.5" fill="{t["muted"]}">LATEST PUSH: {escape(latest_name)} ({escape(latest_date)})  ·  {public_repos} PUBLIC REPOS</text>\n'
        f'  <text x="1472" y="236" text-anchor="end" font-family="{FONT_MONO}" font-size="12.5" fill="{t["dim"]}">SYNCED {escape(today_utc)} UTC</text>\n'
        f'</svg>\n'
    )


def fetch_ci_status(repo_name: str, pushed_date: str) -> tuple[str, str]:
    try:
        data = api_get(f"https://api.github.com/repos/{USERNAME}/{repo_name}/actions/runs?per_page=1")
        runs = data.get("workflow_runs") or []
        if runs:
            run = runs[0]
            concl = run.get("conclusion")
            status = run.get("status")
            if concl == "success":
                return ("CI PASSING", "green")
            if concl == "failure":
                return ("CI FAILING", "pink")
            if status in ("in_progress", "queued"):
                return ("CI RUNNING", "amber")
    except Exception:
        pass
    return (f"LIVE · {pushed_date}", "green")


def render_pin_card(t: dict, repo: dict, ci_label: str, ci_color_key: str) -> str:
    name = repo.get("name", "")
    desc_lines = wrap_lines(repo.get("description") or "", max_chars=56, max_lines=2)
    lang = repo.get("language") or "Code"
    lang_col = LANG_COLORS.get(lang, t["blue"])
    stars = int(repo.get("stargazers_count") or 0)
    forks = int(repo.get("forks_count") or 0)
    pushed = (repo.get("pushed_at") or "")[:10]
    topics = (repo.get("topics") or [])[:4]
    ci_col = t.get(ci_color_key, t["green"])

    desc_svg = "".join(
        f'<text x="28" y="{88 + idx * 22}" font-family="{FONT_SANS}" font-size="15.5" fill="{t["muted"]}">{escape(line)}</text>'
        for idx, line in enumerate(desc_lines)
    )

    topic_svg = []
    tx = 28
    for tp in topics:
        tw = int(round(len(tp) * 7.2 + 20))
        if tx + tw > 712:
            break
        topic_svg.append(
            f'<rect x="{tx}" y="132" width="{tw}" height="24" rx="6" fill="{t["tile"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="148" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{t["blue"]}">{escape(tp)}</text>'
        )
        tx += tw + 8

    pill_w = max(136, int(round(len(ci_label) * 7.4 + 34)))
    pill_x = 712 - pill_w

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 224" role="img" '
        f'aria-label="{escape(name)} repository card — {escape(ci_label)}, {escape(lang)}, {stars} stars">\n'
        f'  <rect x="1" y="1" width="738" height="222" rx="14" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>\n'
        f'  <rect x="28" y="1" width="76" height="3.5" rx="1.75" fill="{t["blue"]}"/>\n'
        f'  <path d="M30 33.5a1.5 1.5 0 0 1 1.5-1.5h11a1.5 1.5 0 0 1 1.5 1.5v13a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 30 46.5v-13zm2.5.5v12h9V34h-9z" fill="{t["dim"]}"/>\n'
        f'  <text x="54" y="46" font-family="{FONT_SANS}" font-size="21" font-weight="700" fill="{t["ink"]}">{escape(name)}</text>\n'
        f'  <rect x="{pill_x}" y="25" width="{pill_w}" height="26" rx="13" fill="{t["tile"]}" stroke="{t["border"]}" stroke-width="1.2"/>\n'
        f'  <circle cx="{pill_x + 16}" cy="38" r="4" fill="{ci_col}"/>\n'
        f'  <text x="{pill_x + 28}" y="42" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{t["muted"]}">{escape(ci_label)}</text>\n'
        f'  {desc_svg}\n'
        f'  {"".join(topic_svg)}\n'
        f'  <circle cx="34" cy="190" r="5.5" fill="{lang_col}"/>\n'
        f'  <text x="48" y="194.5" font-family="{FONT_MONO}" font-size="13.5" font-weight="600" fill="{t["ink"]}">{escape(lang)}</text>\n'
        f'  <text x="150" y="194.5" font-family="{FONT_MONO}" font-size="13.5" fill="{t["dim"]}">★ {stars}   ⑂ {forks}   ·   Updated {escape(pushed)}</text>\n'
        f'  <text x="712" y="194.5" text-anchor="end" font-family="{FONT_MONO}" font-size="13" font-weight="600" fill="{t["blue"]}">View Repo ↗</text>\n'
        f'</svg>\n'
    )


def replace_marker_block(text: str, name: str, new_body: str) -> str:
    start = f"<!--START_SECTION:{name}-->"
    end = f"<!--END_SECTION:{name}-->"
    pattern = re.compile(rf"{re.escape(start)}.*?{re.escape(end)}", re.DOTALL)
    replacement = f"{start}\n{new_body.strip()}\n{end}"
    if not pattern.search(text):
        raise ValueError(f"Missing markers for {name} in README.md")
    return pattern.sub(replacement, text, count=1)


def main():
    user = api_get(f"https://api.github.com/users/{USERNAME}")
    repos = api_get(f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=30&type=owner")
    followers_list = api_get(f"https://api.github.com/users/{USERNAME}/followers?per_page=10")
    active_days = fetch_active_days(USERNAME)
    langs = fetch_language_breakdown(repos)

    avatar_uri = fetch_avatar_b64(user.get("avatar_url", ""), size=360)
    for f in followers_list[:10]:
        f["_b64"] = fetch_avatar_b64(f.get("avatar_url", ""), size=80)

    active_repos = [r for r in repos if not r.get("fork") and r.get("name") not in EXCLUDED_REPOS]
    latest = active_repos[0] if active_repos else {"name": USERNAME, "pushed_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    latest_name = latest["name"]
    latest_date = (latest.get("pushed_at") or "")[:10]
    today_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    public_repos = int(user.get("public_repos") or 0)
    followers_count = int(user.get("followers") or 0)
    uptime = compute_uptime(user.get("created_at", ""))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    repo_by_name = {r.get("name"): r for r in repos}
    for pin_name in PINNED_REPOS:
        pin_repo = repo_by_name.get(pin_name) or api_get(f"https://api.github.com/repos/{USERNAME}/{pin_name}")
        ci_label, ci_color_key = fetch_ci_status(pin_name, (pin_repo.get("pushed_at") or "")[:10])
        slug = pin_name.lower()
        for mode, theme in THEMES.items():
            (OUT_DIR / f"pin-{slug}-{mode}.svg").write_text(
                render_pin_card(theme, pin_repo, ci_label, ci_color_key), encoding="utf-8", newline="\n"
            )

    for mode, theme in THEMES.items():
        (OUT_DIR / f"neofetch-card-{mode}.svg").write_text(
            render_neofetch_card(theme, mode, avatar_uri, uptime, public_repos, active_days, followers_count, active_repos, today_utc),
            encoding="utf-8",
            newline="\n",
        )
        (OUT_DIR / f"followers-card-{mode}.svg").write_text(
            render_followers_card(theme, mode, followers_list, followers_count),
            encoding="utf-8",
            newline="\n",
        )
        (OUT_DIR / f"gauges-card-{mode}.svg").write_text(
            render_gauges_card(theme, active_days, langs, latest_name, latest_date, public_repos, today_utc),
            encoding="utf-8",
            newline="\n",
        )

    top_three = active_repos[:3]
    repo_links = ", ".join(f"[{r['name']}]({r['html_url']})" for r in top_three)
    now_building_md = "\n".join([
        f"- Active repositories: {repo_links}.",
        "- Designing scalable **Java (21/25) &amp; Spring Boot** backends — from ArchUnit-enforced Modular Monoliths to Go + Java Microservices.",
        "- Building end-to-end systems paired with **TypeScript, Angular &amp; React**, backed by **PostgreSQL, Redis &amp; Apache Kafka**.",
        f"- Open to **Java Backend / Full-Stack engineering roles** and technical collaborations *(synced {today_utc} UTC)*.",
    ])

    bar_lines = [f"{lang:<14}{make_bar(pct)}   {pct:5.1f} %" for lang, pct in langs]
    shipping_log_md = "```txt\n" + "\n".join(bar_lines) + "\n```"

    readme = README_PATH.read_text(encoding="utf-8")
    readme = replace_marker_block(readme, "now-building", now_building_md)
    readme = replace_marker_block(readme, "shipping-log", shipping_log_md)
    README_PATH.write_text(readme, encoding="utf-8", newline="\n")
    print(f"Updated live cards & telemetry: {active_days} active days, {len(followers_list)} followers, latest {latest_name}")


if __name__ == "__main__":
    main()
