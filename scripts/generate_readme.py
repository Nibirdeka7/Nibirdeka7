#!/usr/bin/env python3
"""Generate dark/light SVG cards, README.md, and local preview.html for Nibirdeka7."""

from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "profile.json"
CACHE_PATH = ROOT / "data" / "stats-cache.json"
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"
PREVIEW_PATH = ROOT / "preview.html"

SANS_FONT = (
    "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
)
MONO_FONT = "SFMono-Regular, Menlo, Consolas, Liberation Mono, monospace"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "outer": "#0d1117",
        "surface": "#11151d",
        "titlebar": "#0c0f15",
        "border": "#232a3b",
        "track": "#252d40",
        "text": "#f3f5f8",
        "muted": "#8b94a7",
        "accent": "#4b6bff",
        "accent_soft": "#627dff",
        "accent_tint": "#1a2440",
        "status_green": "#34d399",
        "bubble_sub": "#e8edff",
        "cta_dot": "#11151d",
        "cta_bar_fill": "rgba(255,255,255,0.10)",
        "cta_bar_stroke": "rgba(255,255,255,0.20)",
        "cta_sub": "rgba(255,255,255,0.88)",
        "cta_muted": "rgba(255,255,255,0.76)",
        "dot_red": "#ff5f57",
        "dot_yellow": "#febc2e",
        "dot_green": "#28c840",
        "bar_zero": "#252d40",
        "suffix": "",
    },
    "light": {
        "outer": "#ffffff",
        "surface": "#f6f8fa",
        "titlebar": "#eef1f5",
        "border": "#d0d7de",
        "track": "#dfe5ed",
        "text": "#0d1117",
        "muted": "#57606a",
        "accent": "#3b5bff",
        "accent_soft": "#5470ff",
        "accent_tint": "#e8edff",
        "status_green": "#059669",
        "bubble_sub": "#eef2ff",
        "cta_dot": "#0d1117",
        "cta_bar_fill": "rgba(255,255,255,0.14)",
        "cta_bar_stroke": "rgba(255,255,255,0.24)",
        "cta_sub": "rgba(255,255,255,0.94)",
        "cta_muted": "rgba(255,255,255,0.82)",
        "dot_red": "#ff5f57",
        "dot_yellow": "#febc2e",
        "dot_green": "#28c840",
        "bar_zero": "#dfe5ed",
        "suffix": "-light",
    },
}


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def load_json(path: pathlib.Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path: pathlib.Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def http_json(
    url: str,
    token: str | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 12,
) -> Any:
    headers = {
        "User-Agent": "Nibirdeka7-profile-generator",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_live_stats(profile: dict[str, Any], cached: dict[str, Any]) -> dict[str, Any]:
    """Refresh repo dates, language bytes, and contributions when GitHub API is reachable."""
    username = profile["username"]
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    updated = dict(cached)
    updated["repo_pushed_at"] = dict(cached.get("repo_pushed_at", {}))
    updated["language_bytes"] = dict(cached.get("language_bytes", {}))

    if not token:
        return updated

    # 1. REST repos: pushed_at dates
    try:
        repos = http_json(
            f"https://api.github.com/users/{username}/repos?per_page=100",
            token=token,
        )
        if isinstance(repos, list):
            for repo in repos:
                name = repo.get("name")
                pushed = repo.get("pushed_at")
                if name and pushed and name in profile.get("repos", {}):
                    updated["repo_pushed_at"][name] = pushed
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        pass

    # 2. REST language bytes across configured showcase repos
    lang_totals: dict[str, int] = {"Python": 0, "TypeScript": 0, "JavaScript": 0}
    got_any_lang = False
    for slug in profile.get("language_repo_list", []):
        try:
            langs = http_json(
                f"https://api.github.com/repos/{username}/{slug}/languages",
                token=token,
            )
            if isinstance(langs, dict):
                got_any_lang = True
                for lang in lang_totals:
                    lang_totals[lang] += int(langs.get(lang, 0))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            continue
    if got_any_lang and any(v > 0 for v in lang_totals.values()):
        updated["language_bytes"] = lang_totals

    # 3. GraphQL contributions calendar (requires token)
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
              }
            }
          }
        }
      }
    }
    """
    try:
        gql = http_json(
            "https://api.github.com/graphql",
            token=token,
            payload={"query": query, "variables": {"login": username}},
        )
        cal = (
            gql.get("data", {})
            .get("user", {})
            .get("contributionsCollection", {})
            .get("contributionCalendar")
        )
        if cal and cal.get("weeks"):
            weeks = cal["weeks"][-52:]
            weekly = [
                sum(int(day.get("contributionCount", 0)) for day in w.get("contributionDays", []))
                for w in weeks
            ]
            while len(weekly) < 52:
                weekly.insert(0, 0)
            active_days = sum(
                1
                for w in weeks
                for day in w.get("contributionDays", [])
                if int(day.get("contributionCount", 0)) > 0
            )
            updated["total_contributions"] = int(cal.get("totalContributions", sum(weekly)))
            updated["active_days"] = active_days
            updated["weekly_contributions"] = weekly
            updated["is_seed_snapshot"] = False
            updated["last_synced"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        pass

    return updated


def format_month_day(iso_str: str | None) -> str:
    if not iso_str:
        return "recently"
    try:
        cleaned = iso_str.replace("Z", "+00:00")
        parsed = dt.datetime.fromisoformat(cleaned)
        return parsed.strftime("%b %d").replace(" 0", " ")
    except ValueError:
        return "recently"


def load_avatar_data_uri(avatar_rel_path: str) -> str | None:
    """Load local avatar, crop/resize to 180x180 JPEG via Pillow when available."""
    candidates = [
        ROOT / avatar_rel_path,
        ASSETS_DIR / "avatar.jpg",
        ASSETS_DIR / "avatar.png",
        ASSETS_DIR / "avatar.jpeg",
        ASSETS_DIR / "avatar.webp",
    ]
    avatar_file = next((p for p in candidates if p.is_file()), None)
    if avatar_file is None:
        return None

    try:
        from PIL import Image  # type: ignore

        with Image.open(avatar_file) as im:
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (186, 198, 224))
                bg.paste(rgba, mask=rgba.split()[-1])
                rgb = bg
            else:
                rgb = im.convert("RGB")
            w, h = rgb.size
            side = min(w, h)
            left = (w - side) // 2
            top = min(max(int((h - side) * 0.25), 0), h - side)
            cropped = rgb.crop((left, top, left + side, top + side))
            resized = cropped.resize((180, 180), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, format="JPEG", quality=82, optimize=True)
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{encoded}"
    except Exception:
        raw = avatar_file.read_bytes()
        suffix = avatar_file.suffix.lower()
        mime = "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n" or suffix == ".png":
            mime = "image/png"
        elif suffix == ".webp":
            mime = "image/webp"
        encoded = base64.b64encode(raw).decode("ascii")
        return f"data:{mime};base64,{encoded}"


def svg_wrap(
    width: int,
    height: int,
    title: str,
    desc: str,
    styles: str,
    defs: str,
    body: str,
) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <desc>{esc(desc)}</desc>\n"
        f"  <style>\n{styles}\n  </style>\n"
        f"  <defs>\n{defs}\n  </defs>\n"
        f"{body}\n"
        f"</svg>\n"
    )


def title_bar_svg(
    width: int,
    t: dict[str, str],
    tab_left: str,
    tab_right: str,
    clip_id: str,
    inverted: bool = False,
) -> tuple[str, str]:
    bar_fill = t["cta_bar_fill"] if inverted else t["titlebar"]
    line_stroke = t["cta_bar_stroke"] if inverted else t["border"]
    left_fill = t["cta_sub"] if inverted else t["muted"]
    right_fill = t["cta_muted"] if inverted else t["muted"]
    dot_opacity = ' opacity="0.88"' if inverted else ""

    defs = (
        f'    <clipPath id="{clip_id}">\n'
        f'      <rect x="0.5" y="0.5" width="{width - 1}" height="200" rx="20" />\n'
        f"    </clipPath>"
    )
    body = (
        f'  <g clip-path="url(#{clip_id})">\n'
        f'    <rect x="0" y="0" width="{width}" height="34" fill="{bar_fill}" />\n'
        f'    <line x1="0" y1="34" x2="{width}" y2="34" stroke="{line_stroke}" stroke-width="1" />\n'
        f"  </g>\n"
        f'  <circle cx="22" cy="17" r="4.8" fill="{t["dot_red"]}"{dot_opacity} />\n'
        f'  <circle cx="38" cy="17" r="4.8" fill="{t["dot_yellow"]}"{dot_opacity} />\n'
        f'  <circle cx="54" cy="17" r="4.8" fill="{t["dot_green"]}"{dot_opacity} />\n'
        f'  <text x="72" y="21" font-family="{MONO_FONT}" font-size="11.5" '
        f'fill="{left_fill}">{esc(tab_left)}</text>\n'
        f'  <text x="{width - 20}" y="21" text-anchor="end" font-family="{MONO_FONT}" '
        f'font-size="11" fill="{right_fill}">{esc(tab_right)}</text>'
    )
    return defs, body


def render_hero(
    profile: dict[str, Any],
    t: dict[str, str],
    avatar_uri: str | None,
    theme_name: str,
) -> str:
    w, h = 860, 294
    hero = profile["hero"]
    clip_top = f"hero-top-{theme_name}"
    clip_bot = f"hero-bot-{theme_name}"
    clip_av = f"hero-av-{theme_name}"

    bar_defs, bar_body = title_bar_svg(w, t, hero["tab_left"], hero["tab_right"], clip_top)

    defs = (
        f"{bar_defs}\n"
        f'    <clipPath id="{clip_bot}">\n'
        f'      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_av}">\n'
        f'      <circle cx="764" cy="106" r="46" />\n'
        f"    </clipPath>"
    )

    if avatar_uri:
        avatar_block = (
            f'  <circle cx="764" cy="106" r="54" fill="none" stroke="{t["accent_tint"]}" stroke-width="4" />\n'
            f'  <circle cx="764" cy="106" r="49" fill="{t["surface"]}" stroke="{t["accent"]}" stroke-width="2.5" />\n'
            f'  <image href="{avatar_uri}" x="718" y="60" width="92" height="92" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#{clip_av})" />'
        )
    else:
        avatar_block = (
            f'  <circle cx="764" cy="106" r="54" fill="none" stroke="{t["accent_tint"]}" stroke-width="4" />\n'
            f'  <circle cx="764" cy="106" r="49" fill="{t["accent_tint"]}" stroke="{t["accent"]}" stroke-width="2.5" />\n'
            f'  <text x="764" y="118" text-anchor="middle" font-family="{SANS_FONT}" '
            f'font-size="32" font-weight="800" letter-spacing="-0.03em" '
            f'fill="{t["accent"]}">{esc(profile["initials"])}</text>'
        )

    styles = """    @keyframes blink-cursor {
      0%, 48% { opacity: 1; }
      52%, 96% { opacity: 0.14; }
      100% { opacity: 1; }
    }
    @keyframes bubble-in {
      0% { opacity: 0.92; transform: translateY(4px); }
      18%, 100% { opacity: 1; transform: translateY(0); }
    }
    @keyframes pulse-status {
      0%, 100% { opacity: 0.68; }
      50% { opacity: 1; }
    }
    .cursor { animation: blink-cursor 1.15s steps(1, end) infinite; }
    .bubble { animation: bubble-in 4.2s ease-out 1 both; }
    .status-dot { animation: pulse-status 2.1s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) {
      .cursor, .bubble, .status-dot { animation: none; opacity: 1; transform: none; }
    }"""

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="36" y="106" font-family="{SANS_FONT}" font-size="48" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(hero["heading_line_1"])}</text>\n'
        f'  <text x="36" y="158" font-family="{SANS_FONT}" font-size="48" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(hero["heading_line_2"])}'
        f'<tspan class="cursor" font-family="{MONO_FONT}" font-weight="400" dx="2" '
        f'fill="{t["accent"]}">|</tspan></text>\n'
        f'  <text x="36" y="198" font-family="{SANS_FONT}" font-size="14" font-weight="500" '
        f'fill="{t["muted"]}">{esc(hero["subline"])}</text>\n'
        f"{avatar_block}\n"
        f'  <g class="bubble">\n'
        f'    <rect x="524" y="178" width="300" height="60" rx="17" fill="{t["accent"]}" />\n'
        f'    <path d="M808 232 L824 238 L818 220 Z" fill="{t["accent"]}" />\n'
        f'    <text x="546" y="204" font-family="{SANS_FONT}" font-size="15.5" font-weight="700" '
        f'fill="#ffffff">{esc(hero["bubble_title"])}</text>\n'
        f'    <text x="546" y="224" font-family="{SANS_FONT}" font-size="12" font-weight="500" '
        f'fill="{t["bubble_sub"]}">{esc(hero["bubble_sub"])}</text>\n'
        f"  </g>\n"
        f'  <g clip-path="url(#{clip_bot})">\n'
        f'    <rect x="0" y="260" width="{w}" height="34" fill="{t["titlebar"]}" />\n'
        f'    <line x1="0" y1="260" x2="{w}" y2="260" stroke="{t["border"]}" stroke-width="1" />\n'
        f'    <circle class="status-dot" cx="24" cy="277" r="4.2" fill="{t["status_green"]}" />\n'
        f'    <text x="38" y="281" font-family="{MONO_FONT}" font-size="11.2" '
        f'fill="{t["muted"]}">{esc(hero["status_left"])}</text>\n'
        f'    <text x="838" y="281" text-anchor="end" font-family="{MONO_FONT}" font-size="11.2" '
        f'fill="{t["muted"]}">{esc(hero["status_right"])}</text>\n'
        f"  </g>\n"
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="none" stroke="{t["border"]}" stroke-width="1" />'
    )
    return svg_wrap(
        w,
        h,
        "Nibir Deka GitHub Profile Hero",
        "VS Code styled interview intro card for Nibir Deka, 3rd-year CSE at NIT Silchar.",
        styles,
        defs,
        body,
    )


def render_nav_pill(item: dict[str, Any], t: dict[str, str]) -> str:
    w, h = 205, 76
    is_active = bool(item.get("active"))
    fill = t["accent_tint"] if is_active else t["surface"]
    stroke = t["accent"] if is_active else t["border"]
    stroke_w = "1.5" if is_active else "1"
    kicker_fill = t["accent_soft"] if is_active else t["muted"]
    dot_fill = t["accent"] if is_active else t["border"]
    chev_fill = t["accent"] if is_active else t["muted"]

    styles = """    @media (prefers-reduced-motion: reduce) {
      * { animation: none; }
    }"""

    body = (
        f'  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}" />\n'
        f'  <circle cx="19" cy="20" r="3" fill="{dot_fill}" />\n'
        f'  <text x="28" y="23.5" font-family="{MONO_FONT}" font-size="9.5" font-weight="700" '
        f'letter-spacing="0.06em" fill="{kicker_fill}">{esc(item["kicker"])}</text>\n'
        f'  <text x="188" y="23.5" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'font-weight="700" fill="{chev_fill}">&gt;</text>\n'
        f'  <text x="15" y="45" font-family="{SANS_FONT}" font-size="15.5" font-weight="700" '
        f'letter-spacing="-0.02em" fill="{t["text"]}">{esc(item["title"])}</text>\n'
        f'  <text x="15" y="63" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}">{esc(item["sub"])}</text>'
    )
    return svg_wrap(
        w,
        h,
        f'{item["kicker"]}: {item["title"]}',
        f'Jump pill linking to {item["title"]} ({item["sub"]}).',
        styles,
        "",
        body,
    )


def render_flagship(
    profile: dict[str, Any],
    stats: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
) -> str:
    w, h = 860, 248
    cfg = profile["flagship"]
    repo_key = cfg["repo_key"]
    repo = profile["repos"][repo_key]
    pushed = stats.get("repo_pushed_at", {}).get(repo_key) or repo.get("pushed_at")
    updated_label = format_month_day(pushed)
    tab_right = f'github.com/{profile["username"]}/{repo["slug"]}'
    clip_top = f"flag-top-{theme_name}"
    bar_defs, bar_body = title_bar_svg(w, t, cfg["tab_left"], tab_right, clip_top)

    styles = """    @keyframes dot-pulse {
      0%, 100% { opacity: 0.48; }
      45% { opacity: 1; }
    }
    @keyframes bubble-in {
      0% { opacity: 0.92; transform: translateY(4px); }
      20%, 100% { opacity: 1; transform: translateY(0); }
    }
    .bubble { animation: bubble-in 4.6s ease-out 1 both; }
    .d1 { animation: dot-pulse 1.5s ease-in-out 0s infinite; }
    .d2 { animation: dot-pulse 1.5s ease-in-out 0.22s infinite; }
    .d3 { animation: dot-pulse 1.5s ease-in-out 0.44s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .bubble, .d1, .d2, .d3 { animation: none; opacity: 1; transform: none; }
    }"""

    bubble_sub = f'Updated {updated_label} · {cfg["bubble_sub_suffix"]}'

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="36" y="102" font-family="{SANS_FONT}" font-size="46" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_1"])}</text>\n'
        f'  <text x="36" y="152" font-family="{SANS_FONT}" font-size="46" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_2"])}</text>\n'
        f'  <text x="36" y="196" font-family="{SANS_FONT}" font-size="13.5" font-weight="500" '
        f'fill="{t["muted"]}">{esc(cfg["subline"])}</text>\n'
        f'  <g class="bubble">\n'
        f'    <rect x="494" y="142" width="330" height="66" rx="18" fill="{t["accent"]}" />\n'
        f'    <path d="M808 202 L824 208 L818 189 Z" fill="{t["accent"]}" />\n'
        f'    <text x="518" y="171" font-family="{SANS_FONT}" font-size="18" font-weight="700" '
        f'fill="#ffffff">{esc(cfg["bubble_title"])}</text>\n'
        f'    <circle class="d1" cx="778" cy="166" r="3.4" fill="#ffffff" />\n'
        f'    <circle class="d2" cx="791" cy="166" r="3.4" fill="#ffffff" />\n'
        f'    <circle class="d3" cx="804" cy="166" r="3.4" fill="#ffffff" />\n'
        f'    <text x="518" y="193" font-family="{MONO_FONT}" font-size="11.5" '
        f'fill="{t["bubble_sub"]}">{esc(bubble_sub)}</text>\n'
        f"  </g>"
    )
    return svg_wrap(
        w,
        h,
        "Flagship Project: Rail Yatra",
        f"Rail Yatra flagship project card updated {updated_label} with LangGraph and 8-tool MCP server.",
        styles,
        bar_defs,
        body,
    )


def render_pair_card(
    item: dict[str, Any],
    profile: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
) -> str:
    w, h = 420, 234
    repo = profile["repos"][item["repo_key"]]
    tab_right = f'{profile["username"]}/{repo["slug"]}'
    clip_top = f'pair-{item["file"]}-{theme_name}'
    bar_defs, bar_body = title_bar_svg(w, t, item["tab_left"], tab_right, clip_top)

    styles = """    @keyframes dot-pulse {
      0%, 100% { opacity: 0.48; }
      45% { opacity: 1; }
    }
    @keyframes bubble-in {
      0% { opacity: 0.92; transform: translateY(4px); }
      22%, 100% { opacity: 1; transform: translateY(0); }
    }
    .bubble { animation: bubble-in 5s ease-out 1 both; }
    .d1 { animation: dot-pulse 1.6s ease-in-out 0s infinite; }
    .d2 { animation: dot-pulse 1.6s ease-in-out 0.24s infinite; }
    .d3 { animation: dot-pulse 1.6s ease-in-out 0.48s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .bubble, .d1, .d2, .d3 { animation: none; opacity: 1; transform: none; }
    }"""

    if item.get("show_dots"):
        typing_pill = (
            f'  <rect x="106" y="166" width="60" height="32" rx="16" '
            f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2" />\n'
            f'  <circle class="d1" cx="123" cy="182" r="3.4" fill="{t["accent"]}" />\n'
            f'  <circle class="d2" cx="136" cy="182" r="3.4" fill="{t["accent"]}" />\n'
            f'  <circle class="d3" cx="149" cy="182" r="3.4" fill="{t["accent"]}" />'
        )
        bx, bw = 178, 214
    else:
        typing_pill = ""
        bx, bw = 176, 216

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="28" y="96" font-family="{SANS_FONT}" font-size="38" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(item["heading_line_1"])}</text>\n'
        f'  <text x="28" y="138" font-family="{SANS_FONT}" font-size="38" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(item["heading_line_2"])}</text>\n'
        f"{typing_pill}\n"
        f'  <g class="bubble">\n'
        f'    <rect x="{bx}" y="152" width="{bw}" height="58" rx="16" fill="{t["accent"]}" />\n'
        f'    <path d="M{bx + bw - 16} 204 L{bx + bw} 210 L{bx + bw - 6} 192 Z" fill="{t["accent"]}" />\n'
        f'    <text x="{bx + 18}" y="177" font-family="{SANS_FONT}" font-size="16" font-weight="700" '
        f'fill="#ffffff">{esc(item["bubble_title"])}</text>\n'
        f'    <text x="{bx + 18}" y="197" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["bubble_sub"]}">{esc(item["bubble_sub"])}</text>\n'
        f"  </g>"
    )
    return svg_wrap(
        w,
        h,
        f'Project Card: {item["bubble_title"]}',
        f'{item["bubble_title"]}: {item["bubble_sub"]}.',
        styles,
        bar_defs,
        body,
    )


def compute_skill_percentages(profile: dict[str, Any], stats: dict[str, Any]) -> list[dict[str, Any]]:
    lang_bytes = stats.get("language_bytes") or {}
    github_langs = [r["name"] for r in profile["skills"]["rows"] if r.get("source") == "github"]
    max_b = max((int(lang_bytes.get(lang, 0)) for lang in github_langs), default=0)

    resolved: list[dict[str, Any]] = []
    for row in profile["skills"]["rows"]:
        name = row["name"]
        if row.get("source") == "github" and max_b > 0 and int(lang_bytes.get(name, 0)) > 0:
            ratio = int(lang_bytes[name]) / max_b
            pct = max(52, min(94, round(55 + 37 * ratio)))
        else:
            pct = int(row["fallback_pct"])
        resolved.append({**row, "pct": pct})
    return resolved


def render_skills(
    profile: dict[str, Any],
    stats: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
) -> str:
    w, h = 860, 344
    cfg = profile["skills"]
    clip_top = f"skills-top-{theme_name}"
    bar_defs, bar_body = title_bar_svg(w, t, cfg["tab_left"], cfg["tab_right"], clip_top)
    rows = compute_skill_percentages(profile, stats)

    styles = """    @keyframes bar-sweep {
      0% { transform: scaleX(0.68); opacity: 0.92; }
      18%, 88% { transform: scaleX(1); opacity: 1; }
      100% { transform: scaleX(0.68); opacity: 0.92; }
    }
    .bar { transform-box: fill-box; transform-origin: left center; }
    .b0 { animation: bar-sweep 8.5s cubic-bezier(0.22, 1, 0.36, 1) 0s infinite; }
    .b1 { animation: bar-sweep 8.5s cubic-bezier(0.22, 1, 0.36, 1) 0.18s infinite; }
    .b2 { animation: bar-sweep 8.5s cubic-bezier(0.22, 1, 0.36, 1) 0.36s infinite; }
    .b3 { animation: bar-sweep 8.5s cubic-bezier(0.22, 1, 0.36, 1) 0.54s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .bar { animation: none; transform: scaleX(1); opacity: 1; }
    }"""

    defs = (
        f"{bar_defs}\n"
        f'    <linearGradient id="skill-grad-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'      <stop offset="0%" stop-color="{t["accent"]}" />\n'
        f'      <stop offset="100%" stop-color="{t["accent_soft"]}" />\n'
        f"    </linearGradient>"
    )

    track_x = 152
    track_w = 452
    rows_svg: list[str] = []
    y_positions = [184, 224, 264, 304]

    for idx, row in enumerate(rows[:4]):
        yc = y_positions[idx]
        bar_w = round(track_w * (row["pct"] / 100.0), 1)
        rows_svg.append(
            f'  <text x="36" y="{yc + 5}" font-family="{SANS_FONT}" font-size="14.5" '
            f'font-weight="700" fill="{t["text"]}">{esc(row["name"])}</text>\n'
            f'  <rect x="{track_x}" y="{yc - 7}" width="{track_w}" height="14" rx="7" '
            f'fill="{t["track"]}" />\n'
            f'  <rect class="bar b{idx}" x="{track_x}" y="{yc - 7}" width="{bar_w}" height="14" '
            f'rx="7" fill="url(#skill-grad-{theme_name})" />\n'
            f'  <text x="646" y="{yc + 4}" text-anchor="end" font-family="{MONO_FONT}" '
            f'font-size="11.5" fill="{t["muted"]}">{row["pct"]}%</text>\n'
            f'  <rect x="664" y="{yc - 14}" width="160" height="28" rx="14" fill="{t["accent"]}" />\n'
            f'  <text x="744" y="{yc + 4}" text-anchor="middle" font-family="{MONO_FONT}" '
            f'font-size="11" font-weight="700" fill="#ffffff">{esc(row["pill"])}</text>'
        )

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="36" y="92" font-family="{SANS_FONT}" font-size="42" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_1"])}</text>\n'
        f'  <text x="36" y="136" font-family="{SANS_FONT}" font-size="42" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_2"])}</text>\n'
        + "\n".join(rows_svg)
    )
    return svg_wrap(
        w,
        h,
        "Language Skills Proof Bars",
        "Animated bars showing Python, TypeScript, JavaScript, and C++ usage tied to public repositories and DSA.",
        styles,
        defs,
        body,
    )


def render_activity(
    profile: dict[str, Any],
    stats: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
) -> str:
    w, h = 860, 268
    cfg = profile["activity"]
    is_seed = bool(stats.get("is_seed_snapshot", True))
    last_synced = stats.get("last_synced", "")
    tab_right = "snapshot · syncs daily" if is_seed else f"synced {last_synced}"

    active_days = int(stats.get("active_days", 0))
    total_contribs = int(stats.get("total_contributions", 0))
    weekly = [int(v) for v in stats.get("weekly_contributions", [])]
    if len(weekly) < 52:
        weekly = ([0] * (52 - len(weekly))) + weekly
    weekly = weekly[-52:]
    max_week = max(weekly) if weekly else 1
    if max_week <= 0:
        max_week = 1

    clip_top = f"act-top-{theme_name}"
    bar_defs, bar_body = title_bar_svg(w, t, cfg["tab_left"], tab_right, clip_top)

    styles = """    @keyframes spark-rise {
      0% { transform: scaleY(0.72); opacity: 0.78; }
      20%, 92% { transform: scaleY(1); opacity: 1; }
      100% { transform: scaleY(0.72); opacity: 0.78; }
    }
    .spk { transform-box: fill-box; transform-origin: center bottom; }
    .w0 { animation: spark-rise 9s ease-out 0s infinite; }
    .w1 { animation: spark-rise 9s ease-out 0.14s infinite; }
    .w2 { animation: spark-rise 9s ease-out 0.28s infinite; }
    .w3 { animation: spark-rise 9s ease-out 0.42s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .spk { animation: none; transform: scaleY(1); opacity: 1; }
    }"""

    start_x = 36.0
    bar_w = 10.6
    gap = 4.6
    y_base = 226.0
    max_bar_h = 74.0

    bars_svg: list[str] = []
    for i, val in enumerate(weekly):
        x = round(start_x + i * (bar_w + gap), 2)
        if val <= 0:
            bh = 5.0
            by = round(y_base - bh, 2)
            bars_svg.append(
                f'  <rect x="{x}" y="{by}" width="{bar_w}" height="{bh}" rx="2.5" '
                f'fill="{t["bar_zero"]}" />'
            )
        else:
            bh = round(max(10.0, (val / max_week) * max_bar_h), 2)
            by = round(y_base - bh, 2)
            fill = t["accent_soft"] if i >= 40 else t["accent"]
            bucket = min(3, i // 13)
            bars_svg.append(
                f'  <rect class="spk w{bucket}" x="{x}" y="{by}" width="{bar_w}" '
                f'height="{bh}" rx="3.5" fill="{fill}" />'
            )

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="36" y="90" font-family="{SANS_FONT}" font-size="40" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{active_days} active days</text>\n'
        f'  <text x="36" y="130" font-family="{SANS_FONT}" font-size="40" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">in the last year.</text>\n'
        f'  <rect x="658" y="102" width="164" height="28" rx="14" '
        f'fill="{t["accent_tint"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="740" y="120" text-anchor="middle" font-family="{MONO_FONT}" '
        f'font-size="11.5" font-weight="700" fill="{t["accent_soft"]}">{total_contribs:,} contributions</text>\n'
        + "\n".join(bars_svg)
        + f'\n  <text x="36" y="248" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}">{esc(cfg["axis_left"])}</text>\n'
        f'  <text x="822" y="248" text-anchor="end" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}">{esc(cfg["axis_right"])}</text>'
    )
    return svg_wrap(
        w,
        h,
        "Contribution Activity Sparkline",
        f"{active_days} active days and {total_contribs} contributions across 52 weeks.",
        styles,
        bar_defs,
        body,
    )


def render_cta(profile: dict[str, Any], t: dict[str, str], theme_name: str) -> str:
    w, h = 860, 210
    cfg = profile["cta"]
    clip_top = f"cta-top-{theme_name}"
    bar_defs, bar_body = title_bar_svg(
        w,
        t,
        cfg["tab_left"],
        cfg["tab_right"],
        clip_top,
        inverted=True,
    )

    styles = """    @keyframes cta-dot {
      0%, 100% { opacity: 0.48; transform: translateY(0); }
      40% { opacity: 1; transform: translateY(-2.5px); }
    }
    .cd1 { animation: cta-dot 1.5s ease-in-out 0s infinite; }
    .cd2 { animation: cta-dot 1.5s ease-in-out 0.2s infinite; }
    .cd3 { animation: cta-dot 1.5s ease-in-out 0.4s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .cd1, .cd2, .cd3 { animation: none; opacity: 1; transform: none; }
    }"""

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["accent"]}" stroke="{t["accent_soft"]}" stroke-width="1" />\n'
        f"{bar_body}\n"
        f'  <text x="36" y="104" font-family="{SANS_FONT}" font-size="48" font-weight="800" '
        f'letter-spacing="-0.04em" fill="#ffffff">{esc(cfg["heading_line_1"])}</text>\n'
        f'  <text x="36" y="156" font-family="{SANS_FONT}" font-size="48" font-weight="800" '
        f'letter-spacing="-0.04em" fill="#ffffff">{esc(cfg["heading_line_2"])}</text>\n'
        f'  <rect x="698" y="114" width="124" height="60" rx="22" fill="#ffffff" />\n'
        f'  <path d="M802 168 L822 178 L814 156 Z" fill="#ffffff" />\n'
        f'  <circle class="cd1" cx="738" cy="144" r="6" fill="{t["cta_dot"]}" />\n'
        f'  <circle class="cd2" cx="760" cy="144" r="6" fill="{t["cta_dot"]}" />\n'
        f'  <circle class="cd3" cx="782" cy="144" r="6" fill="{t["cta_dot"]}" />'
    )
    return svg_wrap(
        w,
        h,
        "Contact Call to Action",
        "Inverted electric-blue card asking When can we talk? with animated typing bubble linking to LinkedIn.",
        styles,
        bar_defs,
        body,
    )


def picture_tag(name: str, alt: str, width: int) -> str:
    return (
        f"<picture>"
        f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}.svg" />'
        f'<source media="(prefers-color-scheme: light)" srcset="assets/{name}-light.svg" />'
        f'<img alt="{esc(alt)}" src="assets/{name}.svg" width="{width}" />'
        f"</picture>"
    )


def build_readme(profile: dict[str, Any], stats: dict[str, Any]) -> str:
    repos = profile["repos"]
    rail_url = repos["RailYatra"]["url"]
    saar_url = repos["Saar"]["url"]
    twiggy_url = repos["Twiggy"]["url"]
    klip_url = repos["Klip"]["url"]
    scaling_url = repos["Scaling-Train"]["url"]
    mockmate_url = repos["mockmate"]["url"]
    authflow_url = repos["authflow"]["url"]
    arch_url = profile["flagship"]["architecture_url"]
    contact_href = f'mailto:{profile["email"]}' if profile.get("email") else profile["contact_url"]
    mockmate_live = profile["external_links"]["mockmate_live"]
    authflow_npm = profile["external_links"]["authflow_npm"]

    twiggy_extra = ""
    if profile.get("show_twiggy_live_link") and profile["external_links"].get("twiggy_live"):
        twiggy_extra = f' · <a href="{esc(profile["external_links"]["twiggy_live"])}">Live</a>'

    nav_cells = "".join(
        f'<td width="25%" align="center" valign="top">'
        f'<a href="#{nav["anchor"]}">'
        f'{picture_tag(nav["file"], nav["kicker"] + " " + nav["title"], 205)}'
        f"</a></td>"
        for nav in profile["nav_rounds"]
    )

    pair_left, pair_right = profile["project_pair"]
    left_url = repos[pair_left["repo_key"]]["url"]
    right_url = repos[pair_right["repo_key"]]["url"]
    pair_html = (
        "<table><tr>"
        f'<td width="50%" valign="top">'
        f'<a href="{esc(left_url)}">'
        f'{picture_tag(pair_left["file"], pair_left["bubble_title"], 420)}'
        f"</a><br />"
        f'<sub><a href="{esc(left_url)}">Code</a> · {esc(pair_left["caption_text"])}</sub>'
        f"</td>"
        f'<td width="50%" valign="top">'
        f'<a href="{esc(right_url)}">'
        f'{picture_tag(pair_right["file"], pair_right["bubble_title"], 420)}'
        f"</a><br />"
        f'<sub><a href="{esc(right_url)}">Code</a>{twiggy_extra} · {esc(pair_right["caption_text"])}</sub>'
        f"</td>"
        "</tr></table>"
    )

    footer_md = " · ".join(
        f'[{item["label"]}]({item["url"]})' for item in profile["footer_links"]
    )

    lines = [
        '<div align="center">',
        "",
        picture_tag("01-hero", "So, what do you do? Nibir Deka, AI Systems and Backend", 860),
        "",
        f'<sub>{esc(profile["hero"]["caption"])}</sub>',
        "",
        f"<table><tr>{nav_cells}</tr></table>",
        "",
        f'<a href="{esc(rail_url)}">{picture_tag("03-flagship", "Show me your best work: Rail Yatra", 860)}</a>',
        "",
        f'<sub>Rail Yatra · <a href="{esc(rail_url)}">Code</a> · <a href="{esc(arch_url)}">Architecture post</a></sub>',
        "",
        pair_html,
        "",
        "</div>",
        "",
        "#### Round 1: Agents and MCP",
        "",
        "<details>",
        "<summary><strong>Q1. Rail Yatra: Why build an 8-tool MCP server alongside LangGraph instead of a basic chatbot?</strong></summary>",
        "<br />",
        "",
        "Booking logic lives in typed endpoints callable by both the LangGraph web agent and external clients like Claude or Cursor using MCP token access. That keeps rules consistent instead of trapping them inside a chat prompt. It accepts English and Hinglish inputs (`kal`, `parso`), runs fuzzy station search across routes such as New Bongaigaon, Guwahati, and Dibrugarh, applies lower-berth preferences for travelers aged 60 and above, and generates 5-minute booking previews before payment.",
        "",
        "<details>",
        "<summary><strong>Follow-up: How do you stop double-booking across overlapping route segments?</strong></summary>",
        "<br />",
        "",
        f"Seat inventory uses per-segment tracking rather than whole-train locks. When a traveler starts checkout, the backend places a 10-minute hold tied to an idempotency key, waits for verified Razorpay webhooks, and triggers automated refunds on expiry or conflict. Full writeup: [rail-yatra-architecture]({arch_url}).",
        "",
        "</details>",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Q2. Saar: How did benchmark accuracy move from 50% to 100%?</strong></summary>",
        "<br />",
        "",
        f"Saar runs a 6-node LangGraph workflow with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, and deterministic code checks before returning an answer. Services ship with Docker and AWS ECR/EC2 CI/CD. Code: [Nibirdeka7/Saar]({saar_url}).",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Q3. Twiggy Genie: Why put confirmation_id and spend limits in backend code instead of trusting the LLM?</strong></summary>",
        "<br />",
        "",
        f"Prompts cannot enforce money limits reliably. Checkout issues single-use, time-limited `confirmation_id` tokens hashed to exact cart contents, checks inventory with row-level locking, and requires an extra confirmation gate above Rs 2,000. Code: [Nibirdeka7/Twiggy]({twiggy_url}).",
        "",
        "<details>",
        "<summary><strong>Follow-up: What specific guardrails run before and after the agent acts?</strong></summary>",
        "<br />",
        "",
        "Requests pass through `action_grounding_guard`, `cart_mutation_guard`, `injection.py` regex sanitization, data tagging, and audit logging. It exposes a stateless Streamable HTTP MCP endpoint inside FastAPI and was shortlisted for Round 2 of India AI Open (AccioJob).",
        "",
        "</details>",
        "</details>",
        "",
        "#### Round 2: Backends and Shipped Systems",
        "",
        "<details>",
        "<summary><strong>Q4. Klip: How does your video upload and streaming pipeline stay reliable?</strong></summary>",
        "<br />",
        "",
        f"Klip sends uploads directly to Cloudflare R2 with presigned multipart URLs, tracks jobs through Express 5 and a Redis/BullMQ queue, transcodes adaptive fMP4 HLS segments with FFmpeg, persists metadata in Prisma/PostgreSQL, and verifies state transitions with HMAC-signed webhooks feeding a Next.js 16 frontend. Code: [Nibirdeka7/Klip]({klip_url}).",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Q5. Scaling-Train: How do 6 Node.js microservices handle booking consistency?</strong></summary>",
        "<br />",
        "",
        f"An orchestrator Saga coordinates service steps with compensating actions, backed by PostgreSQL row-level locking. Station lookup uses Elasticsearch fuzzy search at under 15ms latency, Apache Kafka handles async events, and a Redis rate-limited API Gateway fronts incoming traffic. Code: [Nibirdeka7/Scaling-Train]({scaling_url}).",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Q6. What else have you shipped with real users?</strong></summary>",
        "<br />",
        "",
        f"- **CSS Olympics**: Built with React Native, React, Node.js, Express, MongoDB, Redis, and WebSockets; used by 350+ students with 100,000+ API calls and 60,000 Redis reads across a 3-day event.",
        f"- **MockMate**: [Live app]({mockmate_live}) · [Repo]({mockmate_url}) · Next.js 14, TypeScript, Convex, n8n, Clerk, and ArcJet.",
        f"- **`@nibir_dev/authflow`**: [npm package]({authflow_npm}) · [Repo]({authflow_url}) · zero-config Express.js and MongoDB auth package.",
        "",
        "</details>",
        "",
        "#### Round 3: Experience, Campus and DSA",
        "",
        "<details>",
        "<summary><strong>Q7. What have you built in internships and on campus?</strong></summary>",
        "<br />",
        "",
        "- **Research Intern, NIT Silchar x Nephrocare India** (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.",
        "- **Software Development Intern, NGN Treemate Pvt. Ltd.** (Nov 2025 to Feb 2026, remote): `startupnortheast.in` connecting 100+ entrepreneurs across 8 Northeast Indian states, plus 10+ REST APIs using Node.js, Express, and Supabase RBAC.",
        "- **Developer Wing Head, CSS NIT Silchar** (since Aug 2025): `css-nits.in` and `labs.css-nits.in` on AWS Amplify, Vercel, and AWS Bedrock; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.",
        "- **Moderator / Web Moderator, Coding Club and GDGC NIT Silchar** (since Aug 2025).",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Q8. Where do your competitive programming stats stand?</strong></summary>",
        "<br />",
        "",
        "- **LeetCode Knight**: rating 1966, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508.",
        "- **Problem focus**: C++ solutions across dynamic programming, graphs, bitwise math, and combinatorics.",
        "- **Hackathons**: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place at CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).",
        "",
        "</details>",
        "",
        '<div align="center">',
        "",
        picture_tag("05-skills-bars", "Have you really used all these? Language proof bars", 860),
        "",
        f'<sub>{esc(profile["skills"]["caption"])}</sub>',
        "",
        picture_tag(
            "06-activity",
            f'{stats["active_days"]} active days and {stats["total_contributions"]} contributions in the last year',
            860,
        ),
        "",
        "</div>",
        "",
        "#### Round 4: Quick Quiz and Off the Clock",
        "",
        "<details>",
        "<summary><strong>Try guessing: what are my 3 default engineering rules? (click to reveal)</strong></summary>",
        "<br />",
        "",
        "1. Put rules in code, not just prompts.",
        "2. Queue expensive calls early.",
        "3. Write plainly.",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Learning.tsx · What am I digging into right now?</strong></summary>",
        "<br />",
        "",
        "Transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking event-loop servers using `poll`/`epoll` (inspired by Build Your Own Redis), vectorless tree retrieval (PageIndex), and open-source prep for GSoC 2027. Weekly notes live on `nibirdeka.in`.",
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>Artist.tsx · What do I do when I close VS Code?</strong></summary>",
        "<br />",
        "",
        "Hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, playing melodies on online harmoniums and keyboards, and badminton.",
        "",
        "</details>",
        "",
        '<div align="center">',
        "",
        f'<a href="{esc(contact_href)}">{picture_tag("07-cta", "When can we talk? Open for 2027 Summer internships", 860)}</a>',
        "",
        "</div>",
        "",
        "```bash",
        profile["cta"]["terminal_command"],
        "```",
        "",
        '<div align="center">',
        "",
        footer_md,
        "",
        "</div>",
        "",
    ]
    return "\n".join(lines)


def build_preview_html(profile: dict[str, Any], stats: dict[str, Any]) -> str:
    repos = profile["repos"]
    rail_url = repos["RailYatra"]["url"]
    saar_url = repos["Saar"]["url"]
    twiggy_url = repos["Twiggy"]["url"]
    klip_url = repos["Klip"]["url"]
    scaling_url = repos["Scaling-Train"]["url"]
    mockmate_url = repos["mockmate"]["url"]
    authflow_url = repos["authflow"]["url"]
    arch_url = profile["flagship"]["architecture_url"]
    contact_href = f'mailto:{profile["email"]}' if profile.get("email") else profile["contact_url"]
    mockmate_live = profile["external_links"]["mockmate_live"]
    authflow_npm = profile["external_links"]["authflow_npm"]

    def img_el(name: str, alt: str, cls: str = "") -> str:
        c = f' class="{cls}"' if cls else ""
        return f'<img{c} data-base="{name}" src="assets/{name}.svg" alt="{esc(alt)}" />'

    nav_html = "\n".join(
        f'<a class="nav-link" href="#{nav["anchor"]}">{img_el(nav["file"], nav["title"])}</a>'
        for nav in profile["nav_rounds"]
    )
    footer_html = " · ".join(
        f'<a href="{esc(item["url"])}" target="_blank" rel="noreferrer">{esc(item["label"])}</a>'
        for item in profile["footer_links"]
    )

    twiggy_live_html = ""
    if profile.get("show_twiggy_live_link") and profile["external_links"].get("twiggy_live"):
        twiggy_live_html = (
            f' · <a href="{esc(profile["external_links"]["twiggy_live"])}" '
            f'target="_blank" rel="noreferrer">Live</a>'
        )

    terminal_data = {
        "help": "Available commands: help, projects, skills, contact, artist",
        "projects": (
            "1. Rail Yatra  -> LangGraph + 8-tool MCP booking agent (TypeScript)\n"
            "2. Saar        -> 6-node LangGraph RAG, 50% to 100% evals (Python)\n"
            "3. Twiggy      -> Guarded FastAPI MCP commerce agent (India AI Open R2)\n"
            "4. Klip        -> R2 + BullMQ + FFmpeg fMP4 HLS video pipeline\n"
            "5. Scaling-Train -> 6 Node.js microservices, Saga, Kafka, Elasticsearch"
        ),
        "skills": (
            "Python     : Saar / Twiggy\n"
            "TypeScript : Rail Yatra / Klip\n"
            "JavaScript : Scaling-Train\n"
            "C++        : 1,000+ DSA · LeetCode Knight (1966)"
        ),
        "contact": (
            "Website    : https://www.nibirdeka.in\n"
            "LinkedIn   : https://linkedin.com/in/nibirdeka\n"
            "LeetCode   : https://leetcode.com/u/NibirDeka7/\n"
            "Codeforces : https://codeforces.com/profile/NibirDeka\n"
            "CodeChef   : https://www.codechef.com/users/nibir_07"
        ),
        "artist": (
            "Off the clock: hand-painting (including a coding and GitHub T-shirt),\n"
            "drawing, online harmoniums and keyboards, and badminton."
        ),
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(profile["display_name"])} · GitHub Profile Preview</title>
  <style>
    :root {{
      --bg: #0d1117;
      --surface: #161b22;
      --card: #11151d;
      --border: #30363d;
      --text: #e6edf3;
      --muted: #8b949e;
      --accent: #4b6bff;
      --link: #6d89ff;
      --code-bg: #161b22;
    }}
    html[data-theme="light"] {{
      --bg: #ffffff;
      --surface: #f6f8fa;
      --card: #f6f8fa;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #57606a;
      --accent: #3b5bff;
      --link: #2f4ee8;
      --code-bg: #f6f8fa;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      line-height: 1.55;
      transition: background 0.2s ease, color 0.2s ease;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 20px;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      font-size: 13px;
    }}
    .topbar-left {{
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      color: var(--muted);
    }}
    .topbar-left strong {{ color: var(--text); }}
    .topbar-actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    button.btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
    }}
    button.btn:hover {{ border-color: var(--accent); color: var(--link); }}
    main {{
      max-width: 896px;
      margin: 24px auto 64px;
      padding: 20px 18px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--bg);
    }}
    .stack {{ display: flex; flex-direction: column; align-items: center; gap: 14px; }}
    .stack img {{ max-width: 100%; height: auto; display: block; }}
    .caption {{
      font-size: 12.5px;
      color: var(--muted);
      text-align: center;
      margin: -4px 0 4px;
    }}
    a {{ color: var(--link); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .nav-grid {{
      width: 100%;
      max-width: 860px;
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
    }}
    .nav-link img {{ width: 100%; height: auto; display: block; }}
    .pair-grid {{
      width: 100%;
      max-width: 860px;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}
    .pair-cell img {{ width: 100%; height: auto; display: block; }}
    .pair-caption {{
      font-size: 12px;
      color: var(--muted);
      margin-top: 6px;
      text-align: center;
    }}
    h4 {{
      margin: 28px 0 10px;
      padding-bottom: 6px;
      border-bottom: 1px solid var(--border);
      font-size: 15px;
      scroll-margin-top: 64px;
    }}
    details {{
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 14px;
      margin-bottom: 10px;
      background: var(--surface);
    }}
    details details {{
      margin-top: 12px;
      background: var(--bg);
    }}
    summary {{
      cursor: pointer;
      font-size: 14px;
      font-weight: 600;
      list-style-position: outside;
    }}
    details p, details ul, details ol {{
      margin: 10px 0 4px;
      font-size: 14px;
    }}
    code {{
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12.5px;
      padding: 1px 5px;
      border-radius: 5px;
      background: rgba(110, 118, 129, 0.22);
    }}
    pre.cmd {{
      margin: 16px auto;
      max-width: 860px;
      padding: 12px 16px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--code-bg);
      overflow-x: auto;
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12.5px;
    }}
    .sim-box {{
      max-width: 860px;
      margin: 14px auto 18px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--card);
      overflow: hidden;
    }}
    .sim-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 14px;
      border-bottom: 1px solid var(--border);
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 11.5px;
      color: var(--muted);
    }}
    .sim-pills {{ display: flex; gap: 6px; flex-wrap: wrap; padding: 10px 14px 4px; }}
    .pill {{
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      border-radius: 999px;
      padding: 4px 10px;
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 11.5px;
      cursor: pointer;
    }}
    .pill:hover {{ border-color: var(--accent); color: var(--link); }}
    .sim-out {{
      margin: 0;
      padding: 10px 14px 14px;
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      white-space: pre-wrap;
      color: var(--text);
      min-height: 76px;
    }}
    .footer {{
      text-align: center;
      font-size: 13px;
      color: var(--muted);
      margin-top: 18px;
    }}
    @media (max-width: 680px) {{
      .nav-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .pair-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left"><strong>Nibirdeka7/Nibirdeka7</strong> · README.md · local preview</div>
    <div class="topbar-actions">
      <button class="btn" id="toggle-details" type="button">Expand All</button>
      <button class="btn" id="toggle-theme" type="button">Switch to Light</button>
    </div>
  </header>

  <main>
    <div class="stack">
      {img_el("01-hero", "So, what do you do?")}
      <div class="caption">{esc(profile["hero"]["caption"])}</div>
      <div class="nav-grid">
        {nav_html}
      </div>
      <a href="{esc(rail_url)}" target="_blank" rel="noreferrer">{img_el("03-flagship", "Rail Yatra flagship card")}</a>
      <div class="caption">Rail Yatra · <a href="{esc(rail_url)}" target="_blank" rel="noreferrer">Code</a> · <a href="{esc(arch_url)}" target="_blank" rel="noreferrer">Architecture post</a></div>
      <div class="pair-grid">
        <div class="pair-cell">
          <a href="{esc(saar_url)}" target="_blank" rel="noreferrer">{img_el("04a-project-saar", "Saar")}</a>
          <div class="pair-caption"><a href="{esc(saar_url)}" target="_blank" rel="noreferrer">Code</a> · 6-node LangGraph RAG pipeline · hybrid BM25 + vector retrieval</div>
        </div>
        <div class="pair-cell">
          <a href="{esc(twiggy_url)}" target="_blank" rel="noreferrer">{img_el("04b-project-twiggy", "Twiggy Genie")}</a>
          <div class="pair-caption"><a href="{esc(twiggy_url)}" target="_blank" rel="noreferrer">Code</a>{twiggy_live_html} · Guarded FastAPI MCP commerce agent · India AI Open R2</div>
        </div>
      </div>
    </div>

    <h4 id="round-1-agents-and-mcp">Round 1: Agents and MCP</h4>
    <details>
      <summary>Q1. Rail Yatra: Why build an 8-tool MCP server alongside LangGraph instead of a basic chatbot?</summary>
      <p>Booking logic lives in typed endpoints callable by both the LangGraph web agent and external clients like Claude or Cursor using MCP token access. That keeps rules consistent instead of trapping them inside a chat prompt. It accepts English and Hinglish inputs (<code>kal</code>, <code>parso</code>), runs fuzzy station search across routes such as New Bongaigaon, Guwahati, and Dibrugarh, applies lower-berth preferences for travelers aged 60 and above, and generates 5-minute booking previews before payment.</p>
      <details>
        <summary>Follow-up: How do you stop double-booking across overlapping route segments?</summary>
        <p>Seat inventory uses per-segment tracking rather than whole-train locks. When a traveler starts checkout, the backend places a 10-minute hold tied to an idempotency key, waits for verified Razorpay webhooks, and triggers automated refunds on expiry or conflict. Full writeup: <a href="{esc(arch_url)}" target="_blank" rel="noreferrer">rail-yatra-architecture</a>.</p>
      </details>
    </details>
    <details>
      <summary>Q2. Saar: How did benchmark accuracy move from 50% to 100%?</summary>
      <p>Saar runs a 6-node LangGraph workflow with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, and deterministic code checks before returning an answer. Services ship with Docker and AWS ECR/EC2 CI/CD. Code: <a href="{esc(saar_url)}" target="_blank" rel="noreferrer">Nibirdeka7/Saar</a>.</p>
    </details>
    <details>
      <summary>Q3. Twiggy Genie: Why put confirmation_id and spend limits in backend code instead of trusting the LLM?</summary>
      <p>Prompts cannot enforce money limits reliably. Checkout issues single-use, time-limited <code>confirmation_id</code> tokens hashed to exact cart contents, checks inventory with row-level locking, and requires an extra confirmation gate above Rs 2,000. Code: <a href="{esc(twiggy_url)}" target="_blank" rel="noreferrer">Nibirdeka7/Twiggy</a>.</p>
      <details>
        <summary>Follow-up: What specific guardrails run before and after the agent acts?</summary>
        <p>Requests pass through <code>action_grounding_guard</code>, <code>cart_mutation_guard</code>, <code>injection.py</code> regex sanitization, data tagging, and audit logging. It exposes a stateless Streamable HTTP MCP endpoint inside FastAPI and was shortlisted for Round 2 of India AI Open (AccioJob).</p>
      </details>
    </details>

    <h4 id="round-2-backends-and-shipped-systems">Round 2: Backends and Shipped Systems</h4>
    <details>
      <summary>Q4. Klip: How does your video upload and streaming pipeline stay reliable?</summary>
      <p>Klip sends uploads directly to Cloudflare R2 with presigned multipart URLs, tracks jobs through Express 5 and a Redis/BullMQ queue, transcodes adaptive fMP4 HLS segments with FFmpeg, persists metadata in Prisma/PostgreSQL, and verifies state transitions with HMAC-signed webhooks feeding a Next.js 16 frontend. Code: <a href="{esc(klip_url)}" target="_blank" rel="noreferrer">Nibirdeka7/Klip</a>.</p>
    </details>
    <details>
      <summary>Q5. Scaling-Train: How do 6 Node.js microservices handle booking consistency?</summary>
      <p>An orchestrator Saga coordinates service steps with compensating actions, backed by PostgreSQL row-level locking. Station lookup uses Elasticsearch fuzzy search at under 15ms latency, Apache Kafka handles async events, and a Redis rate-limited API Gateway fronts incoming traffic. Code: <a href="{esc(scaling_url)}" target="_blank" rel="noreferrer">Nibirdeka7/Scaling-Train</a>.</p>
    </details>
    <details>
      <summary>Q6. What else have you shipped with real users?</summary>
      <ul>
        <li><strong>CSS Olympics</strong>: Built with React Native, React, Node.js, Express, MongoDB, Redis, and WebSockets; used by 350+ students with 100,000+ API calls and 60,000 Redis reads across a 3-day event.</li>
        <li><strong>MockMate</strong>: <a href="{esc(mockmate_live)}" target="_blank" rel="noreferrer">Live app</a> · <a href="{esc(mockmate_url)}" target="_blank" rel="noreferrer">Repo</a> · Next.js 14, TypeScript, Convex, n8n, Clerk, and ArcJet.</li>
        <li><strong><code>@nibir_dev/authflow</code></strong>: <a href="{esc(authflow_npm)}" target="_blank" rel="noreferrer">npm package</a> · <a href="{esc(authflow_url)}" target="_blank" rel="noreferrer">Repo</a> · zero-config Express.js and MongoDB auth package.</li>
      </ul>
    </details>

    <h4 id="round-3-experience-campus-and-dsa">Round 3: Experience, Campus and DSA</h4>
    <details>
      <summary>Q7. What have you built in internships and on campus?</summary>
      <ul>
        <li><strong>Research Intern, NIT Silchar x Nephrocare India</strong> (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.</li>
        <li><strong>Software Development Intern, NGN Treemate Pvt. Ltd.</strong> (Nov 2025 to Feb 2026, remote): <code>startupnortheast.in</code> connecting 100+ entrepreneurs across 8 Northeast Indian states, plus 10+ REST APIs using Node.js, Express, and Supabase RBAC.</li>
        <li><strong>Developer Wing Head, CSS NIT Silchar</strong> (since Aug 2025): <code>css-nits.in</code> and <code>labs.css-nits.in</code> on AWS Amplify, Vercel, and AWS Bedrock; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.</li>
        <li><strong>Moderator / Web Moderator, Coding Club and GDGC NIT Silchar</strong> (since Aug 2025).</li>
      </ul>
    </details>
    <details>
      <summary>Q8. Where do your competitive programming stats stand?</summary>
      <ul>
        <li><strong>LeetCode Knight</strong>: rating 1966, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508.</li>
        <li><strong>Problem focus</strong>: C++ solutions across dynamic programming, graphs, bitwise math, and combinatorics.</li>
        <li><strong>Hackathons</strong>: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place at CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).</li>
      </ul>
    </details>

    <div class="stack" style="margin-top: 22px;">
      {img_el("05-skills-bars", "Language proof bars")}
      <div class="caption">{esc(profile["skills"]["caption"])}</div>
      {img_el("06-activity", "Contribution sparkline")}
    </div>

    <h4 id="round-4-quick-quiz-and-off-the-clock">Round 4: Quick Quiz and Off the Clock</h4>
    <details>
      <summary>Try guessing: what are my 3 default engineering rules? (click to reveal)</summary>
      <ol>
        <li>Put rules in code, not just prompts.</li>
        <li>Queue expensive calls early.</li>
        <li>Write plainly.</li>
      </ol>
    </details>
    <details>
      <summary>Learning.tsx · What am I digging into right now?</summary>
      <p>Transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking event-loop servers using <code>poll</code>/<code>epoll</code> (inspired by Build Your Own Redis), vectorless tree retrieval (PageIndex), and open-source prep for GSoC 2027. Weekly notes live on <code>nibirdeka.in</code>.</p>
    </details>
    <details>
      <summary>Artist.tsx · What do I do when I close VS Code?</summary>
      <p>Hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, playing melodies on online harmoniums and keyboards, and badminton.</p>
    </details>

    <div class="stack" style="margin-top: 22px;">
      <a href="{esc(contact_href)}" target="_blank" rel="noreferrer">{img_el("07-cta", "When can we talk?")}</a>
    </div>

    <pre class="cmd">{esc(profile["cta"]["terminal_command"])}</pre>

    <section class="sim-box" aria-label="Local preview simulator terminal">
      <div class="sim-head">
        <span>terminal · local preview simulator</span>
        <span>stats: {stats["total_contributions"]} contribs / {stats["active_days"]} days</span>
      </div>
      <div class="sim-pills">
        <button class="pill" data-cmd="help" type="button">help</button>
        <button class="pill" data-cmd="projects" type="button">projects</button>
        <button class="pill" data-cmd="skills" type="button">skills</button>
        <button class="pill" data-cmd="contact" type="button">contact</button>
        <button class="pill" data-cmd="artist" type="button">artist</button>
      </div>
      <pre class="sim-out" id="sim-out">$ help
Click a command pill above to inspect outputs from this local preview simulator.</pre>
    </section>

    <div class="footer">{footer_html}</div>
  </main>

  <script>
    const root = document.documentElement;
    const themeBtn = document.getElementById("toggle-theme");
    const detailsBtn = document.getElementById("toggle-details");
    const simOut = document.getElementById("sim-out");
    const outputs = {json.dumps(terminal_data)};

    function applyTheme(next) {{
      root.setAttribute("data-theme", next);
      document.querySelectorAll("img[data-base]").forEach((img) => {{
        const base = img.getAttribute("data-base");
        img.src = next === "light" ? `assets/${{base}}-light.svg` : `assets/${{base}}.svg`;
      }});
      themeBtn.textContent = next === "light" ? "Switch to Dark" : "Switch to Light";
    }}

    themeBtn.addEventListener("click", () => {{
      applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    }});

    let expanded = false;
    detailsBtn.addEventListener("click", () => {{
      expanded = !expanded;
      document.querySelectorAll("main details").forEach((d) => {{
        d.open = expanded;
      }});
      detailsBtn.textContent = expanded ? "Collapse All" : "Expand All";
    }});

    document.querySelectorAll(".pill[data-cmd]").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const cmd = btn.getAttribute("data-cmd");
        simOut.textContent = `$ ${{cmd}}\\n${{outputs[cmd] || ""}}`;
      }});
    }});
  </script>
</body>
</html>
"""


def write_svg(name: str, theme_name: str, content: str) -> None:
    suffix = THEMES[theme_name]["suffix"]
    out = ASSETS_DIR / f"{name}{suffix}.svg"
    out.write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    profile = load_json(CONFIG_PATH)
    cached = load_json(CACHE_PATH)
    stats = fetch_live_stats(profile, cached)

    if stats != cached:
        save_json(CACHE_PATH, stats)

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    avatar_uri = load_avatar_data_uri(profile.get("avatar_path", "assets/avatar.jpg"))

    for theme_name, theme in THEMES.items():
        write_svg("01-hero", theme_name, render_hero(profile, theme, avatar_uri, theme_name))
        for nav in profile["nav_rounds"]:
            write_svg(nav["file"], theme_name, render_nav_pill(nav, theme))
        write_svg("03-flagship", theme_name, render_flagship(profile, stats, theme, theme_name))
        for pair_item in profile["project_pair"]:
            write_svg(
                pair_item["file"],
                theme_name,
                render_pair_card(pair_item, profile, theme, theme_name),
            )
        write_svg("05-skills-bars", theme_name, render_skills(profile, stats, theme, theme_name))
        write_svg("06-activity", theme_name, render_activity(profile, stats, theme, theme_name))
        write_svg("07-cta", theme_name, render_cta(profile, theme, theme_name))

    README_PATH.write_text(build_readme(profile, stats), encoding="utf-8", newline="\n")
    PREVIEW_PATH.write_text(build_preview_html(profile, stats), encoding="utf-8", newline="\n")

    mode = "embedded avatar" if avatar_uri else "ND monogram fallback"
    src = "seed snapshot" if stats.get("is_seed_snapshot") else "live GitHub API"
    print(f"Generated 22 SVGs, README.md, and preview.html ({mode}; stats: {src}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
