"""Builds and updates 3 Pinned Gist Boxes for DawnBreaker207 (pure Python stdlib).

Usage:
  python scripts/update_gists.py --dry-run --preview path/to/gist-preview.html
  python scripts/update_gists.py   # updates real Gists when GIST_TOKEN & GIST_ID_* env vars are set
"""
import argparse
import datetime as dt
import json
import os
import re
import time
import urllib.request
from html import escape
from pathlib import Path

USERNAME = "DawnBreaker207"
EXCLUDED_REPOS = {
    "DawnBreaker207",
    "dawn",
    ".Net-MVC",
    "github-stats",
    "Profile-Setup",
    "Devops-Setup",
    "Job-Profile",
}
MARKUP_LANGS = {"HTML", "CSS", "SCSS", "Less", "TeX"}


def api_get(url: str):
    headers = {
        "User-Agent": "DawnBreaker207-gist-box",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GIST_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ping_site(url: str) -> tuple[str, str]:
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "DawnBreaker207-uptime"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            ms = int((time.perf_counter() - t0) * 1000)
            return f"HTTP {resp.status} · {ms}ms", "[ONLINE]"
    except Exception:
        return "Unreachable", "[DOWN]"


def fetch_ci_badge(repo_name: str) -> tuple[str, str]:
    try:
        data = api_get(f"https://api.github.com/repos/{USERNAME}/{repo_name}/actions/runs?per_page=1")
        runs = data.get("workflow_runs") or []
        if runs:
            concl = runs[0].get("conclusion")
            status = runs[0].get("status")
            if concl == "success":
                return "🟢", "[PASSING]"
            if concl == "failure":
                return "🔴", "[FAILING]"
            if status in ("in_progress", "queued"):
                return "🟡", "[RUNNING]"
    except Exception:
        pass
    return "🔵", "[LIVE]"


def fetch_active_days(user: str) -> int:
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "DawnBreaker207-gist-box"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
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


def make_bar(pct: float, width: int = 20) -> str:
    filled = max(1, min(width, int(round((pct / 100.0) * width))))
    return "█" * filled + "░" * (width - filled)


def build_systems_box(active_days: int, active_repos: list[dict]) -> tuple[str, str]:
    site_info, site_tag = ping_site("https://dawn.io.vn")
    cine_dot, cine_tag = fetch_ci_badge("CinePlex")
    pc_dot, pc_tag = fetch_ci_badge("PC-Retail")
    latest = active_repos[0] if active_repos else {"name": "DawnBreaker207", "pushed_at": ""}
    latest_name = latest.get("name", "")[:18]
    latest_date = (latest.get("pushed_at") or "")[:10]

    lines = [
        f"🌐 {'dawn.io.vn':<13}{site_info:<24}{site_tag}",
        f"{cine_dot} {'CinePlex':<13}{'Java 21 · ArchUnit':<24}{cine_tag}",
        f"{pc_dot} {'PC-Retail':<13}{'Java 25 · Go · k3d':<24}{pc_tag}",
        f"🔥 {'Activity':<13}{f'{active_days} active days (1y)':<24}[ACTIVE]",
        f"🚀 {'Latest Push':<13}{latest_name:<24}{latest_date}",
    ]
    return "🏗️ Live Systems & Uptime", "\n".join(lines)


def build_stats_box(langs: list[tuple[str, float]]) -> tuple[str, str]:
    lines = [
        f"{lang:<13}{make_bar(pct, 22)}  {pct:5.1f}%"
        for lang, pct in langs[:5]
    ]
    while len(lines) < 5:
        lines.append("")
    return "📊 Codebase & Stats", "\n".join(lines[:5])


def build_music_box() -> tuple[str, str]:
    lines = [
        f"🌸 {'J-Pop':<13} Yorushika · Poetic & Atmospheric",
        f"🎻 {'OST':<13} Soulsborne · Epic Boss Themes",
        f"🏎️ {'Eurobeat':<13} High-BPM · Late-Night Coding",
        f"🎧 {'Mode':<13} Deep Work & System Design",
        f"🔁 {'Rotation':<13} On Repeat · Always Playing",
    ]
    return "🎧 Music Rotation", "\n".join(lines)


def build_manga_box() -> tuple[str, str]:
    lines = [
        f"👻 {'Dandadan':<24} Sci-Fi · Occult Action",
        f"🐦 {'Shangri-La Frontier':<24} VRMMO · Boss Raids",
        f"⚔️ {'Bleach':<24} Shonen · Soul Reapers",
        f"💀 {'Overlord':<24} Dark Fantasy · Isekai",
        f"🌑 {'Kage no Jitsuryokusha':<24} Shadow · Comedy Action",
    ]
    return "📚 Favorite Manga", "\n".join(lines)


def format_event_line(ev: dict) -> str | None:
    etype = ev.get("type", "")
    repo = (ev.get("repo", {}).get("name") or "").replace(f"{USERNAME}/", "")
    created = (ev.get("created_at") or "")[:10]
    try:
        date_lbl = dt.datetime.strptime(created, "%Y-%m-%d").strftime("%b %d")
    except Exception:
        date_lbl = created[5:]

    if etype == "PushEvent":
        n = len(ev.get("payload", {}).get("commits") or []) or 1
        verb = f"Pushed {n} commit{'s' if n != 1 else ''} to {repo}"
        icon = "📦"
    elif etype == "PullRequestEvent":
        action = (ev.get("payload", {}).get("action") or "updated").capitalize()
        verb = f"{action} PR in {repo}"
        icon = "🔀"
    elif etype == "CreateEvent":
        ref_type = ev.get("payload", {}).get("ref_type") or "repo"
        verb = f"Created {ref_type} in {repo}"
        icon = "✨"
    elif etype == "ReleaseEvent":
        verb = f"Released {repo}"
        icon = "🏷️"
    elif etype == "IssuesEvent":
        action = (ev.get("payload", {}).get("action") or "updated").capitalize()
        verb = f"{action} issue in {repo}"
        icon = "🐛"
    elif etype == "WatchEvent":
        verb = f"Starred {repo}"
        icon = "⭐"
    else:
        return None

    if len(verb) > 40:
        verb = verb[:39] + "…"
    return f"{icon} {verb:<40} {date_lbl}"


def build_activity_box(active_repos: list[dict]) -> tuple[str, str]:
    lines: list[str] = []
    seen: set[str] = set()
    try:
        events = api_get(f"https://api.github.com/users/{USERNAME}/events/public?per_page=30")
        for ev in events:
            line = format_event_line(ev)
            if line and line not in seen:
                seen.add(line)
                lines.append(line)
            if len(lines) == 5:
                break
    except Exception:
        pass

    # Fallback to recently pushed repos if fewer than 5 public events
    for r in active_repos:
        if len(lines) >= 5:
            break
        rname = r.get("name", "")
        pushed = (r.get("pushed_at") or "")[:10]
        try:
            dl = dt.datetime.strptime(pushed, "%Y-%m-%d").strftime("%b %d")
        except Exception:
            dl = pushed[5:]
        line = f"📦 {'Updated ' + rname:<40} {dl}"
        if line not in seen:
            seen.add(line)
            lines.append(line)

    return "⚡ Recent Activity", "\n".join(lines[:5])


def build_gaming_box() -> tuple[str, str]:
    lines = [
        f"⚔️ {'Elden Ring':<22} Soulslike · Action RPG",
        f"🔥 {'Hades · Soul Knight':<22} Roguelike · Dungeon",
        f"🛡️ {'Dota 2':<22} MOBA · 5v5 Strategy",
        f"🎯 {'CS2':<22} Tactical FPS",
        f"♟️ {'TFT':<22} Auto Battler · Strategy",
    ]
    return "🎮 Gaming & Off-Duty", "\n".join(lines)


def update_gist(gist_id: str, filename: str, content: str, description: str):
    token = (os.environ.get("GIST_TOKEN") or "").strip()
    if not token or not gist_id:
        return
    payload = json.dumps({
        "description": description,
        "files": {filename: {"content": content}},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.github.com/gists/{gist_id}",
        data=payload,
        method="PATCH",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "DawnBreaker207-gist-box",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        resp.read()


def render_preview_html(boxes: list[tuple[str, str]], out_path: Path):
    def section(theme_cls: str, label: str) -> str:
        g_html = "".join(
            f'<div class="card gist"><div class="title">{escape(t)}</div>'
            f'<pre>{escape(body)}</pre></div>'
            for t, body in boxes
        )
        return f'<section class="{theme_cls}"><h2>{label} — GitHub Pinned Gists (6 / 6 Bento Grid)</h2><div class="grid">{g_html}</div></section>'

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Pinned Gist Boxes Preview — DawnBreaker207</title>
<style>
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; background: #090c10; color: #e6edf3; }}
  section {{ padding: 36px 24px; }}
  section.dark {{ background: #0d1117; color: #e6edf3; border-bottom: 1px solid #30363d; }}
  section.light {{ background: #ffffff; color: #1f2328; }}
  h2 {{ max-width: 920px; margin: 0 auto 18px; font-size: 16px; font-weight: 600; opacity: 0.85; }}
  .grid {{ max-width: 920px; margin: 0 auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
  .card {{ border-radius: 8px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between; min-height: 132px; box-sizing: border-box; }}
  .dark .card {{ background: #0d1117; border: 1px solid #30363d; }}
  .light .card {{ background: #ffffff; border: 1px solid #d0d7de; }}
  .title {{ font-size: 14px; font-weight: 600; margin-bottom: 10px; }}
  .dark .title {{ color: #4493f8; }}
  .light .title {{ color: #0969da; }}
  .desc {{ font-size: 12.5px; line-height: 1.45; margin-bottom: 12px; opacity: 0.8; }}
  .meta {{ font-size: 12px; opacity: 0.75; display: flex; align-items: center; gap: 6px; }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}
  pre {{ margin: 0; font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace; font-size: 11.8px; line-height: 1.55; white-space: pre; overflow: hidden; }}
  .dark pre {{ color: #c9d1d9; }}
  .light pre {{ color: #24292f; }}
  @media (max-width: 760px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
  {section("dark", "Dark Mode")}
  {section("light", "Light Mode")}
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Print boxes locally without calling Gist PATCH API")
    parser.add_argument("--preview", type=str, default="", help="Write a local GitHub 2x3 Pinned HTML preview")
    args = parser.parse_args()

    repos = api_get(f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=30&type=owner")
    active_repos = [r for r in repos if not r.get("fork") and r.get("name") not in EXCLUDED_REPOS]
    active_days = fetch_active_days(USERNAME)
    langs = fetch_language_breakdown(repos)

    boxes = [
        build_systems_box(active_days, active_repos),
        build_stats_box(langs),
        build_activity_box(active_repos),
        build_gaming_box(),
        build_music_box(),
        build_manga_box(),
    ]

    for title, body in boxes:
        print(f"\n=== {title} ===")
        print(body)

    if args.preview:
        out = Path(args.preview)
        render_preview_html(boxes, out)
        print(f"\nWrote preview: {out}")

    if not args.dry_run:
        env_keys = [
            "GIST_ID_SYSTEMS",
            "GIST_ID_STATS",
            "GIST_ID_ACTIVITY",
            "GIST_ID_GAMING",
            "GIST_ID_MUSIC",
            "GIST_ID_MANGA",
        ]
        for env_key, (title, body) in zip(env_keys, boxes):
            gid = os.environ.get(env_key, "").strip()
            if gid:
                update_gist(gid, title, body, title)
                print(f"Updated Gist {gid} ({title})")


if __name__ == "__main__":
    main()
