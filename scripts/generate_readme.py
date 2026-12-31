#!/usr/bin/env python3
"""Generate dark/light SVG cards with 3-step chat animations, pill buttons, README.md, and preview.html."""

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
        "panel": "#161c2b",
        "panel_border": "#28334d",
        "titlebar": "#0c0f15",
        "border": "#232a3b",
        "track": "#252d40",
        "text": "#f3f5f8",
        "body_p2": "#c9d1df",
        "muted": "#8b94a7",
        "accent": "#4b6bff",
        "accent_soft": "#627dff",
        "accent_tint": "#1a2440",
        "status_green": "#34d399",
        "bubble_sub": "#e8edff",
        "cta_dot": "#11151d",
        "cta_muted": "rgba(255,255,255,0.78)",
        "dot_red": "#ff5f57",
        "dot_yellow": "#febc2e",
        "dot_green": "#28c840",
        "bar_zero": "#252d40",
        "suffix": "",
    },
    "light": {
        "outer": "#ffffff",
        "surface": "#f6f8fa",
        "panel": "#ffffff",
        "panel_border": "#d0d7de",
        "titlebar": "#eef1f5",
        "border": "#d0d7de",
        "track": "#dfe5ed",
        "text": "#0d1117",
        "body_p2": "#3b434f",
        "muted": "#57606a",
        "accent": "#3b5bff",
        "accent_soft": "#5470ff",
        "accent_tint": "#e8edff",
        "status_green": "#059669",
        "bubble_sub": "#eef2ff",
        "cta_dot": "#0d1117",
        "cta_muted": "rgba(255,255,255,0.84)",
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
    defs_block = f"  <defs>\n{defs}\n  </defs>\n" if defs else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <desc>{esc(desc)}</desc>\n"
        f"  <style>\n{styles}\n  </style>\n"
        f"{defs_block}"
        f"{body}\n"
        f"</svg>\n"
    )


def chat_animation_css(delay_s: float, anchor: str, include_cursor: bool = False, extra_css: str = "") -> str:
    """Shared 10.0s 3-step sequential animation CSS for all 5 chat cards."""
    cursor_css = ""
    if include_cursor:
        cursor_css = f"""    @keyframes hero-cursor {{
      0%, 2.5% {{ opacity: 1; }}
      3.5%, 5.5% {{ opacity: 0.15; }}
      6.5%, 9% {{ opacity: 1; }}
      10%, 12.5% {{ opacity: 0.15; }}
      13.5%, 16% {{ opacity: 1; }}
      17%, 100% {{ opacity: 0; }}
    }}
    .cursor {{
      transform-box: fill-box;
      transform-origin: center;
      animation: hero-cursor 10s steps(1, end) {delay_s}s infinite both;
    }}
"""
    return f"""    @keyframes q-cycle {{
      0%, 88% {{ opacity: 1; }}
      95%, 100% {{ opacity: 0; }}
    }}
    @keyframes wipe-1 {{
      0% {{ transform: translateX(0%); }}
      6%, 100% {{ transform: translateX(104%); }}
    }}
    @keyframes wipe-2 {{
      0%, 6% {{ transform: translateX(0%); }}
      14%, 100% {{ transform: translateX(104%); }}
    }}
    @keyframes sub-fade {{
      0%, 10% {{ opacity: 0; }}
      16%, 88% {{ opacity: 1; }}
      95%, 100% {{ opacity: 0; }}
    }}
    @keyframes think-pop {{
      0%, 15% {{ opacity: 0; transform: scale(0.85); }}
      18%, 31% {{ opacity: 1; transform: scale(1); }}
      35%, 100% {{ opacity: 0; transform: scale(1.04); }}
    }}
    @keyframes dot-bounce {{
      0%, 100% {{ transform: translateY(0px); opacity: 0.45; }}
      40% {{ transform: translateY(-5px); opacity: 1; }}
    }}
    @keyframes reply-pop {{
      0%, 33% {{ opacity: 0; transform: scale(0.94); }}
      38%, 88% {{ opacity: 1; transform: scale(1); }}
      95%, 100% {{ opacity: 0; transform: scale(0.98); }}
    }}
    @keyframes reply-text {{
      0%, 37% {{ opacity: 0; }}
      43%, 88% {{ opacity: 1; }}
      95%, 100% {{ opacity: 0; }}
    }}
    @keyframes pulse-status {{
      0%, 100% {{ opacity: 0.68; }}
      50% {{ opacity: 1; }}
    }}
    .q-wrap {{
      transform-box: fill-box;
      transform-origin: left center;
      animation: q-cycle 10s ease-in-out {delay_s}s infinite both;
    }}
    .curtain-1 {{
      transform-box: fill-box;
      transform-origin: left center;
      animation: wipe-1 10s cubic-bezier(0.22, 1, 0.36, 1) {delay_s}s infinite both;
    }}
    .curtain-2 {{
      transform-box: fill-box;
      transform-origin: left center;
      animation: wipe-2 10s cubic-bezier(0.22, 1, 0.36, 1) {delay_s}s infinite both;
    }}
    .q-sub {{
      transform-box: fill-box;
      transform-origin: left center;
      animation: sub-fade 10s ease-out {delay_s}s infinite both;
    }}
    .think {{
      transform-box: fill-box;
      transform-origin: {anchor};
      animation: think-pop 10s ease-out {delay_s}s infinite both;
    }}
    .td {{
      transform-box: fill-box;
      transform-origin: center;
      animation: dot-bounce 0.85s ease-in-out infinite;
    }}
    .td1 {{ animation-delay: 0s; }}
    .td2 {{ animation-delay: 0.15s; }}
    .td3 {{ animation-delay: 0.30s; }}
    .reply {{
      transform-box: fill-box;
      transform-origin: {anchor};
      animation: reply-pop 10s cubic-bezier(0.22, 1, 0.36, 1) {delay_s}s infinite both;
    }}
    .reply-txt {{
      transform-box: fill-box;
      transform-origin: left center;
      animation: reply-text 10s ease-out {delay_s}s infinite both;
    }}
{cursor_css}{extra_css}    @media (prefers-reduced-motion: reduce) {{
      .q-wrap, .q-sub, .reply, .reply-txt, .rt-1, .rt-2, .rt-3 {{
        animation: none;
        opacity: 1;
        transform: none;
      }}
      .curtain-1, .curtain-2, .cursor, .think, .td {{
        animation: none;
        display: none;
        opacity: 0;
      }}
      .status-dot {{
        animation: none;
        opacity: 1;
      }}
    }}"""


def thinking_bubble_svg(x: int, y: int, tail_side: str, t: dict[str, str]) -> str:
    """Compact 84x44 electric-blue thinking bubble with 3 bouncing white dots."""
    w, h = 84, 44
    if tail_side == "left":
        tail = f'<path d="M{x + 14} {y + 38} L{x} {y + 44} L{x + 6} {y + 28} Z" fill="{t["accent"]}" />'
    else:
        tail = f'<path d="M{x + w - 14} {y + 38} L{x + w} {y + 44} L{x + w - 6} {y + 28} Z" fill="{t["accent"]}" />'
    cy = y + 22
    return (
        f'  <g class="think">\n'
        f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{t["accent"]}" />\n'
        f"    {tail}\n"
        f'    <circle class="td td1" cx="{x + 25}" cy="{cy}" r="4.2" fill="#ffffff" />\n'
        f'    <circle class="td td2" cx="{x + 42}" cy="{cy}" r="4.2" fill="#ffffff" />\n'
        f'    <circle class="td td3" cx="{x + 59}" cy="{cy}" r="4.2" fill="#ffffff" />\n'
        f"  </g>"
    )


def render_hero(
    profile: dict[str, Any],
    t: dict[str, str],
    avatar_uri: str | None,
    theme_name: str,
) -> str:
    """Hero card (860x268) - keeps VS Code chrome, delay 0s."""
    w, h = 860, 268
    hero = profile["hero"]
    clip_card = f"hero-card-{theme_name}"
    clip_av = f"hero-av-{theme_name}"
    clip_c1 = f"hero-c1-{theme_name}"
    clip_c2 = f"hero-c2-{theme_name}"

    defs = (
        f'    <clipPath id="{clip_card}">\n'
        f'      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_av}">\n'
        f'      <circle cx="764" cy="96" r="42" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_c1}">\n'
        f'      <rect x="34" y="64" width="320" height="62" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_c2}">\n'
        f'      <rect x="34" y="122" width="360" height="64" />\n'
        f"    </clipPath>"
    )

    if avatar_uri:
        avatar_block = (
            f'  <circle cx="764" cy="96" r="49" fill="none" stroke="{t["accent_tint"]}" stroke-width="4" />\n'
            f'  <circle cx="764" cy="96" r="44.5" fill="{t["surface"]}" stroke="{t["accent"]}" stroke-width="2.5" />\n'
            f'  <image href="{avatar_uri}" x="722" y="54" width="84" height="84" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#{clip_av})" />'
        )
    else:
        avatar_block = (
            f'  <circle cx="764" cy="96" r="49" fill="none" stroke="{t["accent_tint"]}" stroke-width="4" />\n'
            f'  <circle cx="764" cy="96" r="44.5" fill="{t["accent_tint"]}" stroke="{t["accent"]}" stroke-width="2.5" />\n'
            f'  <text x="764" y="107" text-anchor="middle" font-family="{SANS_FONT}" '
            f'font-size="30" font-weight="800" letter-spacing="-0.03em" '
            f'fill="{t["accent"]}">{esc(profile["initials"])}</text>'
        )

    extra_css = """    .status-dot {
      transform-box: fill-box;
      transform-origin: center;
      animation: pulse-status 2.1s ease-in-out infinite;
    }
"""
    styles = chat_animation_css(0.0, "bottom right", include_cursor=True, extra_css=extra_css)

    think_svg = thinking_bubble_svg(740, 170, "right", t)

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <g clip-path="url(#{clip_card})">\n'
        f'    <rect x="0" y="0" width="{w}" height="34" fill="{t["titlebar"]}" />\n'
        f'    <line x1="0" y1="34" x2="{w}" y2="34" stroke="{t["border"]}" stroke-width="1" />\n'
        f'    <rect x="0" y="234" width="{w}" height="34" fill="{t["titlebar"]}" />\n'
        f'    <line x1="0" y1="234" x2="{w}" y2="234" stroke="{t["border"]}" stroke-width="1" />\n'
        f"  </g>\n"
        f'  <circle cx="22" cy="17" r="4.8" fill="{t["dot_red"]}" />\n'
        f'  <circle cx="38" cy="17" r="4.8" fill="{t["dot_yellow"]}" />\n'
        f'  <circle cx="54" cy="17" r="4.8" fill="{t["dot_green"]}" />\n'
        f'  <text x="72" y="21" font-family="{MONO_FONT}" font-size="11.5" '
        f'fill="{t["muted"]}">{esc(hero["tab_left"])}</text>\n'
        f'  <text x="838" y="21" text-anchor="end" font-family="{MONO_FONT}" '
        f'font-size="11" fill="{t["muted"]}">{esc(hero["tab_right"])}</text>\n'
        f'  <g class="q-wrap">\n'
        f'    <text x="38" y="114" font-family="{SANS_FONT}" font-size="50" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(hero["heading_line_1"])}</text>\n'
        f'    <g clip-path="url(#{clip_c1})">\n'
        f'      <rect class="curtain-1" x="34" y="64" width="320" height="62" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f'    <text x="38" y="168" font-family="{SANS_FONT}" font-size="50" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(hero["heading_line_2"])}'
        f'<tspan class="cursor" font-family="{MONO_FONT}" font-weight="400" dx="2" '
        f'fill="{t["accent"]}">|</tspan></text>\n'
        f'    <g clip-path="url(#{clip_c2})">\n'
        f'      <rect class="curtain-2" x="34" y="122" width="360" height="64" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f"  </g>\n"
        f"{avatar_block}\n"
        f"{think_svg}\n"
        f'  <g class="reply">\n'
        f'    <rect x="524" y="156" width="300" height="58" rx="17" fill="{t["accent"]}" />\n'
        f'    <path d="M808 208 L824 214 L818 196 Z" fill="{t["accent"]}" />\n'
        f'    <g class="reply-txt">\n'
        f'      <text x="546" y="182" font-family="{SANS_FONT}" font-size="15.5" font-weight="700" '
        f'fill="#ffffff">{esc(hero["bubble_title"])}</text>\n'
        f'      <text x="546" y="201" font-family="{SANS_FONT}" font-size="12" font-weight="500" '
        f'fill="{t["bubble_sub"]}">{esc(hero["bubble_sub"])}</text>\n'
        f"    </g>\n"
        f"  </g>\n"
        f'  <circle class="status-dot" cx="24" cy="251" r="4.2" fill="{t["status_green"]}" />\n'
        f'  <text x="38" y="255" font-family="{MONO_FONT}" font-size="11.2" '
        f'fill="{t["muted"]}">{esc(hero["status_left"])}</text>\n'
        f'  <text x="838" y="255" text-anchor="end" font-family="{MONO_FONT}" font-size="11.2" '
        f'fill="{t["muted"]}">{esc(hero["status_right"])}</text>\n'
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="none" stroke="{t["border"]}" stroke-width="1" />'
    )
    return svg_wrap(
        w,
        h,
        "Nibir Deka Hero Card",
        "So, what do you do? Nibir Deka, Full-Stack, Backend and AI, 3rd-year CSE at NIT Silchar.",
        styles,
        defs,
        body,
    )


def render_about(profile: dict[str, Any], t: dict[str, str], theme_name: str) -> str:
    """About Me interview card (860x308) - no dots/bar, delay 0.5s, pure SVG text/tspan."""
    w, h = 860, 308
    cfg = profile["about"]
    clip_q = f"about-q-{theme_name}"

    defs = (
        f'    <clipPath id="{clip_q}">\n'
        f'      <rect x="40" y="34" width="520" height="54" />\n'
        f"    </clipPath>"
    )

    extra_css = """    @keyframes rt-1 {
      0%, 36% { opacity: 0; }
      41%, 88% { opacity: 1; }
      95%, 100% { opacity: 0; }
    }
    @keyframes rt-2 {
      0%, 38% { opacity: 0; }
      43.5%, 88% { opacity: 1; }
      95%, 100% { opacity: 0; }
    }
    @keyframes rt-3 {
      0%, 40% { opacity: 0; }
      46%, 88% { opacity: 1; }
      95%, 100% { opacity: 0; }
    }
    .rt-1 {
      transform-box: fill-box;
      transform-origin: left center;
      animation: rt-1 10s ease-out 0.5s infinite both;
    }
    .rt-2 {
      transform-box: fill-box;
      transform-origin: left center;
      animation: rt-2 10s ease-out 0.5s infinite both;
    }
    .rt-3 {
      transform-box: fill-box;
      transform-origin: left center;
      animation: rt-3 10s ease-out 0.5s infinite both;
    }
"""
    styles = chat_animation_css(0.5, "top left", include_cursor=False, extra_css=extra_css)
    think_svg = thinking_bubble_svg(44, 102, "left", t)

    p1_lines = cfg["p1"]
    p2_lines = cfg["p2"]

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="816" y="38" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["muted"]}" opacity="0.78">{esc(cfg["corner_label"])}</text>\n'
        f'  <g class="q-wrap">\n'
        f'    <text x="44" y="72" font-family="{SANS_FONT}" font-size="34" font-weight="800" '
        f'letter-spacing="-0.035em" fill="{t["text"]}">{esc(cfg["question"])}</text>\n'
        f'    <g clip-path="url(#{clip_q})">\n'
        f'      <rect class="curtain-1" x="40" y="34" width="520" height="54" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f"  </g>\n"
        f"{think_svg}\n"
        f'  <g class="reply">\n'
        f'    <rect x="44" y="102" width="772" height="172" rx="16" '
        f'fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1" />\n'
        f'    <rect x="56" y="118" width="4" height="140" rx="2" fill="{t["accent"]}" />\n'
        f'    <text class="rt-1" x="76" y="132" font-family="{SANS_FONT}" font-size="13" '
        f'font-weight="600" fill="{t["status_green"]}">{esc(cfg["tagline"])}</text>\n'
        f'    <text class="rt-2" x="76" y="157" font-family="{SANS_FONT}" font-size="13.2" '
        f'font-weight="400" fill="{t["text"]}">\n'
        f'      <tspan x="76" dy="0">{esc(p1_lines[0])}</tspan>\n'
        f'      <tspan x="76" dy="19.5">{esc(p1_lines[1])}</tspan>\n'
        f'      <tspan x="76" dy="19.5">{esc(p1_lines[2])}</tspan>\n'
        f"    </text>\n"
        f'    <text class="rt-3" x="76" y="220" font-family="{SANS_FONT}" font-size="13.2" '
        f'font-weight="400" fill="{t["body_p2"]}">\n'
        f'      <tspan x="76" dy="0">{esc(p2_lines[0])}</tspan>\n'
        f'      <tspan x="76" dy="19.5">{esc(p2_lines[1])}</tspan>\n'
        f'      <tspan x="76" dy="19.5">{esc(p2_lines[2])}</tspan>\n'
        f"    </text>\n"
        f"  </g>"
    )
    return svg_wrap(
        w,
        h,
        "About Nibir Deka",
        "Tell me about yourself. Bio card for Nibir Deka, third-year CSE at NIT Silchar, CGPA 8.98, LeetCode Knight 2006.",
        styles,
        defs,
        body,
    )


def render_flagship(
    profile: dict[str, Any],
    stats: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
) -> str:
    """Flagship card (860x232) - no dots/bar, delay 1.0s, stray dots removed from answered bubble."""
    w, h = 860, 232
    cfg = profile["flagship"]
    repo_key = cfg["repo_key"]
    repo = profile["repos"][repo_key]
    pushed = stats.get("repo_pushed_at", {}).get(repo_key) or repo.get("pushed_at")
    updated_label = format_month_day(pushed)
    bubble_sub = f'Updated {updated_label} · {cfg["bubble_sub_suffix"]}'

    clip_c1 = f"flag-c1-{theme_name}"
    clip_c2 = f"flag-c2-{theme_name}"
    defs = (
        f'    <clipPath id="{clip_c1}">\n'
        f'      <rect x="34" y="42" width="420" height="58" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_c2}">\n'
        f'      <rect x="34" y="96" width="380" height="58" />\n'
        f"    </clipPath>"
    )

    styles = chat_animation_css(1.0, "bottom right", include_cursor=False)
    think_svg = thinking_bubble_svg(740, 150, "right", t)

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="824" y="38" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["muted"]}" opacity="0.78">{esc(cfg["corner_label"])}</text>\n'
        f'  <g class="q-wrap">\n'
        f'    <text x="38" y="88" font-family="{SANS_FONT}" font-size="46" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_1"])}</text>\n'
        f'    <g clip-path="url(#{clip_c1})">\n'
        f'      <rect class="curtain-1" x="34" y="42" width="420" height="58" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f'    <text x="38" y="138" font-family="{SANS_FONT}" font-size="46" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_2"])}</text>\n'
        f'    <g clip-path="url(#{clip_c2})">\n'
        f'      <rect class="curtain-2" x="34" y="96" width="380" height="58" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f"  </g>\n"
        f'  <text class="q-sub" x="38" y="178" font-family="{SANS_FONT}" font-size="14" font-weight="500" '
        f'fill="{t["muted"]}">{esc(cfg["subline"])}</text>\n'
        f"{think_svg}\n"
        f'  <g class="reply">\n'
        f'    <rect x="466" y="128" width="358" height="66" rx="18" fill="{t["accent"]}" />\n'
        f'    <path d="M808 188 L824 194 L818 175 Z" fill="{t["accent"]}" />\n'
        f'    <g class="reply-txt">\n'
        f'      <text x="490" y="157" font-family="{SANS_FONT}" font-size="18" font-weight="700" '
        f'fill="#ffffff">{esc(cfg["bubble_title"])}</text>\n'
        f'      <text x="490" y="179" font-family="{MONO_FONT}" font-size="10.8" '
        f'fill="{t["bubble_sub"]}">{esc(bubble_sub)}</text>\n'
        f"    </g>\n"
        f"  </g>"
    )
    return svg_wrap(
        w,
        h,
        "Flagship Project: Rail Yatra",
        f"Rail Yatra flagship card updated {updated_label}. Conversational train booking and 8-tool MCP server.",
        styles,
        defs,
        body,
    )


def render_pair_card(
    item: dict[str, Any],
    t: dict[str, str],
    theme_name: str,
    delay_s: float,
) -> str:
    """Side-by-side project tile (420x220) - no dots/bar, clean 3-step chat animation."""
    w, h = 420, 220
    cid = item["file"]
    clip_c1 = f"{cid}-c1-{theme_name}"
    clip_c2 = f"{cid}-c2-{theme_name}"
    defs = (
        f'    <clipPath id="{clip_c1}">\n'
        f'      <rect x="24" y="28" width="260" height="50" />\n'
        f"    </clipPath>\n"
        f'    <clipPath id="{clip_c2}">\n'
        f'      <rect x="24" y="72" width="260" height="48" />\n'
        f"    </clipPath>"
    )

    styles = chat_animation_css(delay_s, "bottom right", include_cursor=False)
    think_svg = thinking_bubble_svg(308, 158, "right", t)
    bx, bw = 176, 216

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="392" y="34" text-anchor="end" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}" opacity="0.78">{esc(item["corner_label"])}</text>\n'
        f'  <g class="q-wrap">\n'
        f'    <text x="28" y="66" font-family="{SANS_FONT}" font-size="38" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(item["heading_line_1"])}</text>\n'
        f'    <g clip-path="url(#{clip_c1})">\n'
        f'      <rect class="curtain-1" x="24" y="28" width="260" height="50" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f'    <text x="28" y="106" font-family="{SANS_FONT}" font-size="38" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(item["heading_line_2"])}</text>\n'
        f'    <g clip-path="url(#{clip_c2})">\n'
        f'      <rect class="curtain-2" x="24" y="72" width="260" height="48" fill="{t["surface"]}" />\n'
        f"    </g>\n"
        f"  </g>\n"
        f'  <text class="q-sub" x="28" y="131" font-family="{SANS_FONT}" font-size="12.5" font-weight="500" '
        f'fill="{t["muted"]}">{esc(item["subline"])}</text>\n'
        f"{think_svg}\n"
        f'  <g class="reply">\n'
        f'    <rect x="{bx}" y="148" width="{bw}" height="54" rx="16" fill="{t["accent"]}" />\n'
        f'    <path d="M{bx + bw - 16} 196 L{bx + bw} 202 L{bx + bw - 6} 184 Z" fill="{t["accent"]}" />\n'
        f'    <g class="reply-txt">\n'
        f'      <text x="{bx + 18}" y="172" font-family="{SANS_FONT}" font-size="16" font-weight="700" '
        f'fill="#ffffff">{esc(item["bubble_title"])}</text>\n'
        f'      <text x="{bx + 18}" y="191" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["bubble_sub"]}">{esc(item["bubble_sub"])}</text>\n'
        f"    </g>\n"
        f"  </g>"
    )
    return svg_wrap(
        w,
        h,
        f'Project Card: {item["bubble_title"]}',
        f'{item["bubble_title"]}: {item["subline"]} ({item["bubble_sub"]}).',
        styles,
        defs,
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
    """Skills card (860x316) - calm animated horizontal bars."""
    w, h = 860, 316
    cfg = profile["skills"]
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
        f'    <linearGradient id="skill-grad-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'      <stop offset="0%" stop-color="{t["accent"]}" />\n'
        f'      <stop offset="100%" stop-color="{t["accent_soft"]}" />\n'
        f"    </linearGradient>"
    )

    track_x = 152
    track_w = 452
    y_positions = [160, 198, 236, 274]
    rows_svg: list[str] = []

    for idx, row in enumerate(rows[:4]):
        yc = y_positions[idx]
        bar_w = round(track_w * (row["pct"] / 100.0), 1)
        rows_svg.append(
            f'  <text x="38" y="{yc + 5}" font-family="{SANS_FONT}" font-size="14.5" '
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
        f'  <text x="824" y="38" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["muted"]}" opacity="0.78">{esc(cfg["corner_label"])}</text>\n'
        f'  <text x="38" y="72" font-family="{SANS_FONT}" font-size="42" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{esc(cfg["heading_line_1"])}</text>\n'
        f'  <text x="38" y="116" font-family="{SANS_FONT}" font-size="42" font-weight="800" '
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


def render_stack(profile: dict[str, Any], t: dict[str, str]) -> str:
    """Tech Stack card (860x342) - no dots/bar, editable pill rows from config/profile.json."""
    w = 860
    groups = profile.get("tech_stack", [])
    y_start = 104
    row_gap = 38
    h = max(320, y_start + len(groups) * row_gap + 10)

    styles = """    @keyframes stack-row {
      0% { opacity: 0.88; transform: translateX(-4px); }
      14%, 92% { opacity: 1; transform: translateX(0px); }
      100% { opacity: 0.88; transform: translateX(-4px); }
    }
    .sr {
      transform-box: fill-box;
      transform-origin: left center;
      animation: stack-row 9s cubic-bezier(0.22, 1, 0.36, 1) infinite both;
    }
    .sr0 { animation-delay: 0s; }
    .sr1 { animation-delay: 0.12s; }
    .sr2 { animation-delay: 0.24s; }
    .sr3 { animation-delay: 0.36s; }
    .sr4 { animation-delay: 0.48s; }
    .sr5 { animation-delay: 0.60s; }
    @media (prefers-reduced-motion: reduce) {
      .sr { animation: none; opacity: 1; transform: none; }
    }"""

    rows_svg: list[str] = []
    for idx, entry in enumerate(groups):
        yc = y_start + idx * row_gap
        group_name = entry["group"]
        is_ai = group_name.lower().startswith("ai")
        chip_fill = t["accent_tint"] if is_ai else t["panel"]
        chip_stroke = t["accent"] if is_ai else t["panel_border"]
        chip_text = t["accent_soft"] if is_ai else t["text"]

        cx = 160
        chips: list[str] = []
        for item in entry.get("items", []):
            cw = max(36, round(len(item) * 6.5 + 18))
            chips.append(
                f'    <rect x="{cx}" y="{yc - 13}" width="{cw}" height="26" rx="13" '
                f'fill="{chip_fill}" stroke="{chip_stroke}" stroke-width="1" />\n'
                f'    <text x="{cx + cw / 2:.1f}" y="{yc + 4}" text-anchor="middle" '
                f'font-family="{MONO_FONT}" font-size="10.8" font-weight="600" '
                f'fill="{chip_text}">{esc(item)}</text>'
            )
            cx += cw + 7

        delay_cls = f"sr{idx}" if idx < 6 else "sr5"
        rows_svg.append(
            f'  <g class="sr {delay_cls}">\n'
            f'    <text x="38" y="{yc + 4}" font-family="{SANS_FONT}" font-size="12" '
            f'font-weight="700" fill="{t["muted"]}">{esc(group_name)}</text>\n'
            + "\n".join(chips)
            + "\n  </g>"
        )

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="824" y="38" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["muted"]}" opacity="0.78">05 / stack</text>\n'
        f'  <text x="38" y="64" font-family="{SANS_FONT}" font-size="30" font-weight="800" '
        f'letter-spacing="-0.035em" fill="{t["text"]}">What&apos;s in your toolkit?</text>\n'
        + "\n".join(rows_svg)
    )
    return svg_wrap(
        w,
        h,
        "Tech Stack",
        "Grouped technology stack across Languages, Frontend, Backend, AI and Agents, Data and ORMs, and Queues and Cloud.",
        styles,
        "",
        body,
    )


def render_activity(
    profile: dict[str, Any],
    stats: dict[str, Any],
    t: dict[str, str],
) -> str:
    """Activity sparkline card (860x244) - calm animated sparkline bars."""
    w, h = 860, 244
    cfg = profile["activity"]
    is_seed = bool(stats.get("is_seed_snapshot", True))
    last_synced = stats.get("last_synced", "")
    corner_right = "snapshot · syncs daily" if is_seed else f"synced {last_synced}"

    active_days = int(stats.get("active_days", 0))
    total_contribs = int(stats.get("total_contributions", 0))
    weekly = [int(v) for v in stats.get("weekly_contributions", [])]
    if len(weekly) < 52:
        weekly = ([0] * (52 - len(weekly))) + weekly
    weekly = weekly[-52:]
    max_week = max(weekly) if weekly else 1
    if max_week <= 0:
        max_week = 1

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

    start_x = 38.0
    bar_w = 10.6
    gap = 4.58
    y_base = 204.0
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
        f'  <text x="824" y="38" text-anchor="end" font-family="{MONO_FONT}" font-size="11" '
        f'fill="{t["muted"]}" opacity="0.78">{esc(corner_right)}</text>\n'
        f'  <text x="38" y="68" font-family="{SANS_FONT}" font-size="40" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">{active_days} active days</text>\n'
        f'  <text x="38" y="108" font-family="{SANS_FONT}" font-size="40" font-weight="800" '
        f'letter-spacing="-0.04em" fill="{t["text"]}">in the last year.</text>\n'
        f'  <rect x="658" y="80" width="166" height="28" rx="14" '
        f'fill="{t["accent_tint"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <text x="741" y="98" text-anchor="middle" font-family="{MONO_FONT}" '
        f'font-size="11.5" font-weight="700" fill="{t["accent_soft"]}">{total_contribs:,} contributions</text>\n'
        + "\n".join(bars_svg)
        + f'\n  <text x="38" y="226" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}">{esc(cfg["axis_left"])}</text>\n'
        f'  <text x="824" y="226" text-anchor="end" font-family="{MONO_FONT}" font-size="10.5" '
        f'fill="{t["muted"]}">{esc(cfg["axis_right"])}</text>'
    )
    return svg_wrap(
        w,
        h,
        "Contribution Activity Sparkline",
        f"{active_days} active days and {total_contribs} contributions across 52 weeks.",
        styles,
        "",
        body,
    )


def render_cta(profile: dict[str, Any], t: dict[str, str]) -> str:
    """Closing inverted blue CTA card (860x192) - gently pulsing white typing bubble."""
    w, h = 860, 192
    cfg = profile["cta"]

    styles = """    @keyframes cta-dot {
      0%, 100% { opacity: 0.48; transform: translateY(0); }
      40% { opacity: 1; transform: translateY(-2.5px); }
    }
    .cd1, .cd2, .cd3 { transform-box: fill-box; transform-origin: center; }
    .cd1 { animation: cta-dot 1.5s ease-in-out 0s infinite; }
    .cd2 { animation: cta-dot 1.5s ease-in-out 0.2s infinite; }
    .cd3 { animation: cta-dot 1.5s ease-in-out 0.4s infinite; }
    @media (prefers-reduced-motion: reduce) {
      .cd1, .cd2, .cd3 { animation: none; opacity: 1; transform: none; }
    }"""

    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" '
        f'fill="{t["accent"]}" stroke="{t["accent_soft"]}" stroke-width="1" />\n'
        f'  <text x="38" y="40" font-family="{MONO_FONT}" font-size="11.5" '
        f'fill="{t["cta_muted"]}">{esc(cfg["corner_label"])}</text>\n'
        f'  <text x="38" y="100" font-family="{SANS_FONT}" font-size="50" font-weight="800" '
        f'letter-spacing="-0.04em" fill="#ffffff">{esc(cfg["heading_line_1"])}</text>\n'
        f'  <text x="38" y="152" font-family="{SANS_FONT}" font-size="50" font-weight="800" '
        f'letter-spacing="-0.04em" fill="#ffffff">{esc(cfg["heading_line_2"])}</text>\n'
        f'  <rect x="698" y="92" width="124" height="62" rx="22" fill="#ffffff" />\n'
        f'  <path d="M802 148 L822 158 L814 136 Z" fill="#ffffff" />\n'
        f'  <circle class="cd1" cx="738" cy="123" r="6" fill="{t["cta_dot"]}" />\n'
        f'  <circle class="cd2" cx="760" cy="123" r="6" fill="{t["cta_dot"]}" />\n'
        f'  <circle class="cd3" cx="782" cy="123" r="6" fill="{t["cta_dot"]}" />'
    )
    return svg_wrap(
        w,
        h,
        "Contact Call to Action",
        "Inverted electric-blue card asking When can we talk? with animated typing bubble.",
        styles,
        "",
        body,
    )


def pill_width(label: str) -> int:
    return max(80, round(len(label) * 7.8 + 34))


def render_pill(label: str, t: dict[str, str]) -> str:
    w = pill_width(label)
    h = 32
    styles = "    @media (prefers-reduced-motion: reduce) { * { animation: none; } }"
    body = (
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" '
        f'fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />\n'
        f'  <circle cx="16" cy="16" r="2.8" fill="{t["accent"]}" />\n'
        f'  <text x="{round((w + 8) / 2, 1)}" y="20" text-anchor="middle" '
        f'font-family="{MONO_FONT}" font-size="11.5" font-weight="600" '
        f'fill="{t["text"]}">{esc(label)}</text>'
    )
    return svg_wrap(
        w,
        h,
        f"{label} link pill",
        f"Minimalist link pill button for {label}.",
        styles,
        "",
        body,
    )


def picture_tag(name: str, alt: str, width: str | int) -> str:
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
    website_url = profile["website_url"]
    contact_href = f'mailto:{profile["email"]}' if profile.get("email") else profile["contact_url"]
    mockmate_live = profile["external_links"]["mockmate_live"]
    authflow_npm = profile["external_links"]["authflow_npm"]

    pair_left, pair_right = profile["project_pair"]
    left_url = repos[pair_left["repo_key"]]["url"]
    right_url = repos[pair_right["repo_key"]]["url"]

    pair_line = (
        f'<a href="{esc(left_url)}">'
        f'{picture_tag(pair_left["file"], pair_left["bubble_title"], "48.5%")}'
        f"</a>&nbsp;&nbsp;"
        f'<a href="{esc(right_url)}">'
        f'{picture_tag(pair_right["file"], pair_right["bubble_title"], "48.5%")}'
        f"</a>"
    )

    pills_line = "&nbsp;&nbsp;".join(
        f'<a href="{esc(item["url"])}">'
        f'{picture_tag("pill-" + item["slug"], item["label"], pill_width(item["label"]))}'
        f"</a>"
        for item in profile["footer_links"]
    )

    twiggy_deep_note = ""
    if profile.get("show_twiggy_live_link") and profile["external_links"].get("twiggy_live"):
        twiggy_deep_note = f' · [Live]({profile["external_links"]["twiggy_live"]})'

    lines = [
        f'<p align="center"><a href="{esc(website_url)}">{picture_tag("01-hero", "So, what do you do? Nibir Deka, Full-Stack, Backend and AI", 860)}</a></p>',
        "",
        f'<p align="center"><a href="{esc(website_url)}">{picture_tag("01b-about", "Tell me about yourself: Nibir Deka bio card", 860)}</a></p>',
        "",
        f'<p align="center"><a href="{esc(rail_url)}">{picture_tag("02-flagship", "Show me your best work: Rail Yatra", 860)}</a><br /><sub>Rail Yatra · <a href="{esc(rail_url)}">Code</a> · <a href="{esc(arch_url)}">Architecture post</a></sub></p>',
        "",
        f'<p align="center">{pair_line}</p>',
        "",
        f'<p align="center">{picture_tag("04-skills", "Have you really used all these? Language proof bars", 860)}</p>',
        "",
        f'<p align="center">{picture_tag("04b-stack", "Tech stack: languages, frontend, backend, AI agents, data, queues and cloud", 860)}</p>',
        "",
        f'<p align="center">{picture_tag("05-activity", str(stats["active_days"]) + " active days in the last year", 860)}</p>',
        "",
        f'<p align="center"><a href="{esc(contact_href)}">{picture_tag("06-cta", "When can we talk? Open for 2027 internships", 860)}</a></p>',
        "",
        f'<p align="center">{pills_line}</p>',
        "",
        "<br />",
        "",
        "<details>",
        "<summary><sub>Deep dive: architecture notes, more projects &amp; experience</sub></summary>",
        "<br />",
        "",
        "**Architecture Notes**",
        f"- **Rail Yatra** ([Code]({rail_url}) · [Writeup]({arch_url})): typed booking endpoints shared by the LangGraph web agent and an 8-tool MCP server (usable from Claude or Cursor). Supports English and Hinglish inputs (`kal`, `parso`), fuzzy station search (New Bongaigaon, Guwahati, Dibrugarh), lower-berth preferences for travelers aged 60+, 5-minute booking previews, per-segment seat tracking, 10-minute idempotent holds, verified Razorpay webhooks, and automated refunds on conflict or expiry.",
        f"- **Saar** ([Code]({saar_url})): 6-node LangGraph RAG pipeline with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, and deterministic code checks that moved benchmark evals from 50% to 100%. Ships with Docker and AWS ECR/EC2 CI/CD.",
        f"- **Twiggy Genie** ([Code]({twiggy_url}){twiggy_deep_note}): stateless Streamable HTTP MCP endpoint inside FastAPI. Uses single-use `confirmation_id` tokens hashed to cart contents, row-level locking, an extra confirmation gate above Rs 2,000, `action_grounding_guard`, `cart_mutation_guard`, `injection.py` regex checks, and audit logging. Shortlisted for Round 2 of India AI Open (AccioJob).",
        "",
        "**More Shipped Systems**",
        f"- **Klip** ([Code]({klip_url})): Cloudflare R2 presigned multipart uploads, Express 5, Redis/BullMQ queue, FFmpeg adaptive fMP4 HLS segments, Prisma/PostgreSQL, HMAC-signed webhooks, Next.js 16.",
        f"- **Scaling-Train** ([Code]({scaling_url})): 6 Node.js microservices using an orchestrator Saga, PostgreSQL row-level locking, Elasticsearch fuzzy search (<15ms), Apache Kafka events, and a Redis rate-limited API Gateway.",
        f"- **CSS Olympics**: React Native, React, Node.js, Express, MongoDB, Redis, and WebSockets; 350+ students, 100,000+ API calls, and 60,000 Redis reads across a 3-day event.",
        f"- **MockMate** ([Live]({mockmate_live}) · [Code]({mockmate_url})): Next.js 14, TypeScript, Convex, n8n, Clerk, ArcJet.",
        f"- **`@nibir_dev/authflow`** ([npm]({authflow_npm}) · [Code]({authflow_url})): zero-config Express.js and MongoDB auth package.",
        "",
        "**Experience &amp; Campus**",
        "- **Research Intern, NIT Silchar x Nephrocare India** (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.",
        "- **Software Development Intern, NGN Treemate Pvt. Ltd.** (Nov 2025 to Feb 2026, remote): `startupnortheast.in` connecting 100+ entrepreneurs across 8 Northeast Indian states; 10+ REST APIs with Node.js, Express, and Supabase RBAC.",
        "- **Developer Wing Head, CSS NIT Silchar** (since Aug 2025): `css-nits.in` and `labs.css-nits.in` on AWS Amplify, Vercel, and AWS Bedrock; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.",
        "- **Moderator / Web Moderator**, Coding Club and GDGC NIT Silchar (since Aug 2025).",
        "",
        "**Competitive Programming &amp; Recognition**",
        "- **LeetCode Knight**: rating 2006, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508 (C++ focus on DP, graphs, bitwise, combinatorics).",
        "- **Hackathons**: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).",
        "",
        "**Rules, Learning &amp; Off the Clock**",
        "- **3 engineering rules**: (1) Put rules in code, not just prompts. (2) Queue expensive calls early. (3) Write plainly.",
        "- **Learning.tsx**: transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking `poll`/`epoll` servers, vectorless tree retrieval (PageIndex), and GSoC 2027 prep.",
        "- **Artist.tsx**: hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, online harmoniums and keyboards, and badminton.",
        "",
        "</details>",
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
    website_url = profile["website_url"]
    contact_href = f'mailto:{profile["email"]}' if profile.get("email") else profile["contact_url"]
    mockmate_live = profile["external_links"]["mockmate_live"]
    authflow_npm = profile["external_links"]["authflow_npm"]

    def img_el(name: str, alt: str) -> str:
        return f'<img data-base="{name}" src="assets/{name}.svg" alt="{esc(alt)}" />'

    pills_html = "\n".join(
        f'<a href="{esc(item["url"])}" target="_blank" rel="noreferrer">'
        f'{img_el("pill-" + item["slug"], item["label"])}</a>'
        for item in profile["footer_links"]
    )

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
      --border: #30363d;
      --text: #e6edf3;
      --muted: #8b949e;
      --accent: #4b6bff;
      --link: #6d89ff;
    }}
    html[data-theme="light"] {{
      --bg: #ffffff;
      --surface: #f6f8fa;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #57606a;
      --accent: #3b5bff;
      --link: #2f4ee8;
    }}
    * {{ box-sizing: border-box; }}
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
    .flow {{ display: flex; flex-direction: column; align-items: center; gap: 16px; }}
    .flow > a, .flow > img {{ max-width: 860px; width: 100%; display: block; }}
    .flow img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
    .subrow {{
      font-size: 12px;
      color: var(--muted);
      text-align: center;
      margin-top: -8px;
    }}
    .pair {{
      width: 100%;
      max-width: 860px;
      display: flex;
      justify-content: center;
      gap: 16px;
    }}
    .pair a {{ width: 48.5%; display: block; }}
    .pair img {{ width: 100%; height: auto; display: block; }}
    .pills {{
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 10px;
      margin-top: 2px;
    }}
    .pills a {{ display: inline-block; }}
    .pills img {{ display: block; height: 32px; width: auto; }}
    a {{ color: var(--link); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    details {{
      margin-top: 22px;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 14px;
      background: var(--surface);
      font-size: 13.5px;
    }}
    summary {{ cursor: pointer; color: var(--muted); }}
    details p {{ margin: 12px 0 4px; font-weight: 700; }}
    details ul {{ margin: 4px 0 8px; padding-left: 20px; }}
    code {{
      font-family: SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
      padding: 1px 5px;
      border-radius: 5px;
      background: rgba(110, 118, 129, 0.22);
    }}
    @media (max-width: 640px) {{
      .pair {{ flex-direction: column; }}
      .pair a {{ width: 100%; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left"><strong>Nibirdeka7/Nibirdeka7</strong> · minimalist preview · {stats["total_contributions"]} contribs / {stats["active_days"]} days</div>
    <div class="topbar-actions">
      <button class="btn" id="replay-anims" type="button">Replay Animations</button>
      <button class="btn" id="toggle-details" type="button">Toggle Deep Dive</button>
      <button class="btn" id="toggle-theme" type="button">Switch to Light</button>
    </div>
  </header>

  <main>
    <div class="flow">
      <a href="{esc(website_url)}" target="_blank" rel="noreferrer">{img_el("01-hero", "So, what do you do?")}</a>
      <a href="{esc(website_url)}" target="_blank" rel="noreferrer">{img_el("01b-about", "Tell me about yourself")}</a>
      <a href="{esc(rail_url)}" target="_blank" rel="noreferrer">{img_el("02-flagship", "Rail Yatra flagship card")}</a>
      <div class="subrow">Rail Yatra · <a href="{esc(rail_url)}" target="_blank" rel="noreferrer">Code</a> · <a href="{esc(arch_url)}" target="_blank" rel="noreferrer">Architecture post</a></div>
      <div class="pair">
        <a href="{esc(saar_url)}" target="_blank" rel="noreferrer">{img_el("03a-saar", "Saar")}</a>
        <a href="{esc(twiggy_url)}" target="_blank" rel="noreferrer">{img_el("03b-twiggy", "Twiggy Genie")}</a>
      </div>
      {img_el("04-skills", "Language proof bars")}
      {img_el("04b-stack", "Tech stack")}
      {img_el("05-activity", "Contribution sparkline")}
      <a href="{esc(contact_href)}" target="_blank" rel="noreferrer">{img_el("06-cta", "When can we talk?")}</a>
      <div class="pills">{pills_html}</div>
    </div>

    <details id="deep-dive">
      <summary><sub>Deep dive: architecture notes, more projects &amp; experience</sub></summary>
      <p>Architecture Notes</p>
      <ul>
        <li><strong>Rail Yatra</strong> (<a href="{esc(rail_url)}" target="_blank" rel="noreferrer">Code</a> · <a href="{esc(arch_url)}" target="_blank" rel="noreferrer">Writeup</a>): typed booking endpoints shared by the LangGraph web agent and an 8-tool MCP server. English and Hinglish inputs (<code>kal</code>, <code>parso</code>), fuzzy station search, lower-berth preferences (60+), 5-minute previews, per-segment seat tracking, 10-minute idempotent holds, verified Razorpay webhooks, and automated refunds.</li>
        <li><strong>Saar</strong> (<a href="{esc(saar_url)}" target="_blank" rel="noreferrer">Code</a>): 6-node LangGraph RAG pipeline with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, deterministic checks (50% to 100% evals), Docker and AWS ECR/EC2 CI/CD.</li>
        <li><strong>Twiggy Genie</strong> (<a href="{esc(twiggy_url)}" target="_blank" rel="noreferrer">Code</a>): stateless Streamable HTTP MCP endpoint inside FastAPI. Single-use <code>confirmation_id</code> tokens hashed to cart contents, row-level locking, confirmation gate above Rs 2,000, grounding and injection guards, audit logging. Shortlisted for Round 2 of India AI Open (AccioJob).</li>
      </ul>
      <p>More Shipped Systems</p>
      <ul>
        <li><strong>Klip</strong> (<a href="{esc(klip_url)}" target="_blank" rel="noreferrer">Code</a>): Cloudflare R2 presigned multipart uploads, Express 5, Redis/BullMQ queue, FFmpeg adaptive fMP4 HLS segments, Prisma/PostgreSQL, HMAC-signed webhooks, Next.js 16.</li>
        <li><strong>Scaling-Train</strong> (<a href="{esc(scaling_url)}" target="_blank" rel="noreferrer">Code</a>): 6 Node.js microservices, orchestrator Saga, PostgreSQL row-level locking, Elasticsearch fuzzy search (&lt;15ms), Apache Kafka events, Redis rate-limited API Gateway.</li>
        <li><strong>CSS Olympics</strong>: React Native, React, Node.js, Express, MongoDB, Redis, WebSockets; 350+ students, 100,000+ API calls, 60,000 Redis reads across a 3-day event.</li>
        <li><strong>MockMate</strong> (<a href="{esc(mockmate_live)}" target="_blank" rel="noreferrer">Live</a> · <a href="{esc(mockmate_url)}" target="_blank" rel="noreferrer">Code</a>): Next.js 14, TypeScript, Convex, n8n, Clerk, ArcJet.</li>
        <li><strong><code>@nibir_dev/authflow</code></strong> (<a href="{esc(authflow_npm)}" target="_blank" rel="noreferrer">npm</a> · <a href="{esc(authflow_url)}" target="_blank" rel="noreferrer">Code</a>): zero-config Express.js and MongoDB auth package.</li>
      </ul>
      <p>Experience &amp; Campus</p>
      <ul>
        <li><strong>Research Intern, NIT Silchar x Nephrocare India</strong> (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.</li>
        <li><strong>Software Development Intern, NGN Treemate Pvt. Ltd.</strong> (Nov 2025 to Feb 2026, remote): <code>startupnortheast.in</code> connecting 100+ entrepreneurs across 8 Northeast Indian states; 10+ REST APIs with Node.js, Express, and Supabase RBAC.</li>
        <li><strong>Developer Wing Head, CSS NIT Silchar</strong> (since Aug 2025): <code>css-nits.in</code> and <code>labs.css-nits.in</code>; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.</li>
        <li><strong>Moderator / Web Moderator</strong>, Coding Club and GDGC NIT Silchar (since Aug 2025).</li>
      </ul>
      <p>Competitive Programming &amp; Recognition</p>
      <ul>
        <li><strong>LeetCode Knight</strong>: rating 2006, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508.</li>
        <li><strong>Hackathons</strong>: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).</li>
      </ul>
      <p>Rules, Learning &amp; Off the Clock</p>
      <ul>
        <li><strong>3 engineering rules</strong>: (1) Put rules in code, not just prompts. (2) Queue expensive calls early. (3) Write plainly.</li>
        <li><strong>Learning.tsx</strong>: transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking <code>poll</code>/<code>epoll</code> servers, PageIndex tree retrieval, and GSoC 2027 prep.</li>
        <li><strong>Artist.tsx</strong>: hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, online harmoniums and keyboards, and badminton.</li>
      </ul>
    </details>
  </main>

  <script>
    const root = document.documentElement;
    const themeBtn = document.getElementById("toggle-theme");
    const detailsBtn = document.getElementById("toggle-details");
    const replayBtn = document.getElementById("replay-anims");
    const deepDive = document.getElementById("deep-dive");

    function refreshImages(cacheBust) {{
      const isLight = root.getAttribute("data-theme") === "light";
      const suffix = cacheBust ? `?t=${{cacheBust}}` : "";
      document.querySelectorAll("img[data-base]").forEach((img) => {{
        const base = img.getAttribute("data-base");
        img.src = isLight ? `assets/${{base}}-light.svg${{suffix}}` : `assets/${{base}}.svg${{suffix}}`;
      }});
    }}

    themeBtn.addEventListener("click", () => {{
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      refreshImages(Date.now());
      themeBtn.textContent = next === "light" ? "Switch to Dark" : "Switch to Light";
    }});

    replayBtn.addEventListener("click", () => {{
      refreshImages(Date.now());
    }});

    detailsBtn.addEventListener("click", () => {{
      deepDive.open = !deepDive.open;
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
        write_svg("01b-about", theme_name, render_about(profile, theme, theme_name))
        write_svg("02-flagship", theme_name, render_flagship(profile, stats, theme, theme_name))
        pair_delays = [1.5, 2.0]
        for idx, pair_item in enumerate(profile["project_pair"]):
            write_svg(
                pair_item["file"],
                theme_name,
                render_pair_card(pair_item, theme, theme_name, pair_delays[idx]),
            )
        write_svg("04-skills", theme_name, render_skills(profile, stats, theme, theme_name))
        write_svg("04b-stack", theme_name, render_stack(profile, theme))
        write_svg("05-activity", theme_name, render_activity(profile, stats, theme))
        write_svg("06-cta", theme_name, render_cta(profile, theme))
        for link in profile["footer_links"]:
            write_svg("pill-" + link["slug"], theme_name, render_pill(link["label"], theme))

    README_PATH.write_text(build_readme(profile, stats), encoding="utf-8", newline="\n")
    PREVIEW_PATH.write_text(build_preview_html(profile, stats), encoding="utf-8", newline="\n")

    total_svgs = 18 + 2 * len(profile["footer_links"])
    mode = "embedded avatar" if avatar_uri else "ND monogram fallback"
    src = "seed snapshot" if stats.get("is_seed_snapshot") else "live GitHub API"
    print(f"Generated {total_svgs} SVGs, README.md, and preview.html ({mode}; stats: {src}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
