#!/usr/bin/env python3
"""Self-hosted, responsive SVG cards with terminal-first visual language."""
from __future__ import annotations

import html
import math
import re
import shlex
from pathlib import Path
from typing import Any

WIDTHS = {"compact": 380, "medium": 600, "wide": 840}
THEMES = {
    "dark": {"panel": "#0d1117", "border": "#30363d", "text": "#e6edf3", "muted": "#8b949e", "cyan": "#79c0ff", "green": "#7ee787", "amber": "#d2a8ff", "track": "#21262d"},
    "light": {"panel": "#f6f8fa", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e", "cyan": "#0969da", "green": "#1a7f37", "amber": "#8250df", "track": "#eaeef2"},
}
LANG_COLORS = {
    "Rust": "#dea584", "Python": "#3572A5", "Dart": "#00B4AB", "C": "#555555", "C++": "#f34b7d",
    "Java": "#b07219", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Shell": "#89e051",
    "HTML": "#e34c26", "CSS": "#563d7c", "Go": "#00ADD8", "Kotlin": "#A97BFF", "Swift": "#F05138",
    "Ruby": "#701516", "PHP": "#4F5D95", "SQL": "#e38c00", "Dockerfile": "#384d54",
}
FONT = 'ui-monospace,"JetBrains Mono","SF Mono",Menlo,Consolas,monospace'


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _clip(text: str, chars: int) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= chars else text[: max(0, chars - 1)].rstrip() + "…"


def _wrap(text: str, chars: int, lines: int = 2) -> list[str]:
    words = re.sub(r"\s+", " ", str(text or "")).split()
    output: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= chars:
            current = candidate
        else:
            if current:
                output.append(current)
            current = word
            if len(output) >= lines:
                break
    if current and len(output) < lines:
        output.append(current)
    if len(output) == lines and words:
        joined = " ".join(words)
        if len(joined) > sum(len(part) for part in output) + len(output) - 1:
            output[-1] = _clip(output[-1], chars)
    return output or [""]


def terminal_card(theme: str, layout: str, profile: dict[str, Any], activity: dict[str, Any] | None) -> str:
    """Render an animated terminal-style profile from CV and public GitHub data.

    ``focus --current`` and ``uptime --public`` are deliberate presentation commands,
    not shell programs. Their outputs are populated from the CV projection and the
    current public GitHub snapshot.
    """
    colors, width = THEMES[theme], WIDTHS[layout]
    pad = 18 if width < 600 else 24
    name = str(profile.get("display_name") or "Developer")
    headline = str(profile.get("headline") or "")
    activity = activity or {}
    repo = str(activity.get("repo") or "").strip()
    commit_message = str(activity.get("message") or "").strip()
    commit_sha = str(activity.get("sha") or "").strip()

    # The focus is a concise excerpt of the actual CV headline, never a fixed stack.
    focus = headline.split("|")[-1].strip() if headline else ""
    if not focus:
        focus = headline.strip()
    focus = _clip(focus, 34) or "Focus not specified in CV"

    public_repos = activity.get("public_repos")
    followers = activity.get("followers")
    stars_total = activity.get("stars_total")
    public_metrics = []
    if public_repos is not None:
        public_metrics.append(f"{int(public_repos)} repos")
    if followers is not None:
        public_metrics.append(f"{int(followers)} followers")
    if stars_total is not None:
        public_metrics.append(f"{int(stars_total)} stars")
    uptime_result = " · ".join(public_metrics) if public_metrics else "Public GitHub metrics unavailable"

    command_size = 12 if width < 600 else 13
    result_size = 15 if width < 600 else 16
    lines: list[tuple[str, str, str, int]] = [
        ("cmd", "whoami", "cyan", command_size),
        ("result", name, "text", result_size + 3),
        ("cmd", "focus --current", "cyan", command_size),
        ("result", focus, "green", result_size + 1),
    ]
    if repo and commit_message:
        git_command = f"git -C {shlex.quote(repo)} log -1 --oneline"
        git_result = f"{commit_sha} {commit_message}".strip()
        lines.extend([
            ("cmd", git_command, "cyan", command_size),
            ("result", git_result, "amber", result_size),
        ])
    lines.extend([
        ("cmd", "uptime --public", "cyan", command_size),
        ("result", uptime_result, "muted", result_size),
    ])

    row_h = 28 if width >= 600 else 26
    top = 62
    rendered = []
    animation_css = []
    cursor = 0.25
    content_height = top
    for index, (kind, value, role, size) in enumerate(lines):
        y = top + index * row_h + 18
        max_chars = max(18, int((width - 2 * pad) / (size * 0.62)))
        display_value = _clip(value, max_chars - (4 if kind == "cmd" else 0))
        if kind == "cmd":
            body = f'<tspan fill="{colors["cyan"]}">~ $ </tspan><tspan fill="{colors["text"]}">{_esc(display_value)}</tspan>'
            space_attr = ' xml:space="preserve"'
        else:
            body = _esc(display_value)
            space_attr = ""
        rendered.append(
            f'<g class="line{index}"><text x="{pad}" y="{y}" fill="{colors[role]}" '
            f'font-size="{size}" font-weight="{"600" if kind == "result" else "400"}"{space_attr}>{body}</text></g>'
        )
        content_height = max(content_height, y + 9)
        delay = cursor
        # Use smooth ease-out (like stack/overview cards) instead of steps(1,end):
        # discrete opacity jumps on SVG <g> inside <img> can fail to repaint in Chromium/VS Code webviews.
        animation_css.append(f'.line{index}{{animation:show .28s ease-out {delay:.2f}s both}}')
        cursor += (max(0.35, len(value) * 0.018) if kind == "cmd" else 0.30) + (0.18 if kind == "cmd" else 0)

    height = max(210, content_height + 32)
    title_repo = repo or "public"
    owner = str(activity.get("github_username") or profile.get("github_username") or "developer")
    title = f"{owner}@github · {title_repo}/"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">
<title id="title">{_esc(name)} — terminal profile</title><desc id="desc">{_esc(name)}. { _esc(headline) }. Animated terminal-style profile showing CV identity and focus, the latest available public repository commit, and public GitHub metrics.</desc>
<style>
text{{font-family:{FONT};white-space:pre}} .caret{{animation:blink 1s steps(1,end) infinite}} @keyframes blink{{50%{{opacity:0}}}} @keyframes show{{from{{opacity:0}}to{{opacity:1}}}}
{"".join(animation_css)}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important}}}}
</style>
<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="10" fill="{colors['panel']}" stroke="{colors['border']}"/>
<path d="M1 42h{width-2}" stroke="{colors['border']}"/>
<circle cx="{pad}" cy="21" r="5" fill="{colors['green']}"/><text x="{pad+14}" y="26" font-size="12" fill="{colors['muted']}">{_esc(title)}</text>
{"".join(rendered)}
<text x="{pad}" y="{height-13}" font-size="14" fill="{colors['cyan']}">~ $</text><rect class="caret" x="{pad+39}" y="{height-29}" width="8" height="17" fill="{colors['cyan']}"/>
</svg>'''

def stack_card(theme: str, layout: str, languages: list[dict[str, Any]], tools: list[str], window_days: int) -> str:
    colors, width = THEMES[theme], WIDTHS[layout]
    pad = 18 if width < 600 else 24
    rows_per_line = {"compact": 2, "medium": 3, "wide": 4}[layout]
    bar_x, bar_y, bar_w = pad, 61, width - 2 * pad
    if len(languages) > 8:
        lang_items = languages[:7] + [{"name": "Other", "share": sum(float(item.get("share", 0)) for item in languages[7:])}]
    else:
        lang_items = list(languages[:8])
    if not lang_items:
        lang_items = [{"name": "No language data", "share": 1.0}]
    total = sum(max(0.0, float(x.get("share", 0))) for x in lang_items) or 1.0
    rects, legend = [], []
    x = float(bar_x)
    for index, item in enumerate(lang_items):
        share = max(0.0, float(item.get("share", 0))) / total
        segment_w = share * bar_w
        color = LANG_COLORS.get(item["name"], "#8b949e")
        rects.append(f'<rect class="seg s{index}" x="{x:.2f}" y="{bar_y}" width="{max(1,segment_w-1):.2f}" height="10" fill="{color}"/>')
        col = index % rows_per_line
        row = index // rows_per_line
        col_w = bar_w / rows_per_line
        lx = pad + col * col_w
        ly = 104 + row * 25
        legend.append(f'<g class="legend l{index}"><circle cx="{lx+4:.1f}" cy="{ly-4}" r="4" fill="{color}"/><text x="{lx+14:.1f}" y="{ly}" font-size="13" fill="{colors["text"]}">{_esc(item["name"].lower())}</text><text x="{lx+col_w-4:.1f}" y="{ly}" font-size="12" text-anchor="end" fill="{colors["muted"]}">{float(item.get("share",0))*100:.1f}%</text></g>')
    legend_rows = math.ceil(len(lang_items) / rows_per_line)
    y = 104 + legend_rows * 25 + 10
    tool_text = " · ".join(tools[:12]) or "Technologies listed in the CV"
    tool_lines = _wrap(tool_text, max(25, int((bar_w - 175) / 8)), 3)
    tool_svg = [f'<text x="{pad}" y="{y}" font-size="12" fill="{colors["muted"]}">technologies</text>']
    for i, line in enumerate(tool_lines):
        tool_svg.append(f'<text x="{pad+112}" y="{y+i*22}" font-size="14" fill="{colors["text"]}">{_esc(line)}</text>')
    y += len(tool_lines) * 22 + 19
    height = y + 4
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">
<title id="title">Technology stack</title><desc id="desc">Language shares in public repositories updated in the last {window_days} days, plus technologies from the CV.</desc>
<style>text{{font-family:{FONT}}}.seg{{transform-box:fill-box;transform-origin:left;animation:grow .85s cubic-bezier(.2,.7,.2,1) both}}.legend{{animation:fade .35s ease-out both}}@keyframes grow{{from{{transform:scaleX(0)}}}}@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}} .s1{{animation-delay:.08s}} .s2{{animation-delay:.16s}} .s3{{animation-delay:.24s}} .s4{{animation-delay:.32s}} .s5{{animation-delay:.4s}} .s6{{animation-delay:.48s}} .s7{{animation-delay:.56s}} .l1{{animation-delay:.08s}} .l2{{animation-delay:.16s}} .l3{{animation-delay:.24s}} .l4{{animation-delay:.32s}} .l5{{animation-delay:.4s}} .l6{{animation-delay:.48s}} .l7{{animation-delay:.56s}} @media(prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important}}}}</style>
<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="10" fill="{colors['panel']}" stroke="{colors['border']}"/><path d="M1 42h{width-2}" stroke="{colors['border']}"/>
<text x="{pad}" y="26" font-size="13" fill="{colors['muted']}"><tspan fill="{colors['cyan']}">~ $ </tspan>stack · dépôts publics actifs</text><text x="{width-pad}" y="26" text-anchor="end" font-size="11" fill="{colors['muted']}">{window_days} days</text>
<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="10" rx="5" fill="{colors['track']}"/>
<clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">{"".join(rects)}</g>
{"".join(legend)}{"".join(tool_svg)}
</svg>'''


def overview_card(theme: str, layout: str, stats: dict[str, Any]) -> str:
    colors, width = THEMES[theme], WIDTHS[layout]
    pad = 18 if width < 600 else 24
    items = [
        ("public repositories", stats.get("repositories", 0)),
        ("stars", stats.get("stars", 0)),
        ("forks", stats.get("forks", 0)),
        ("followers", stats.get("followers", 0)),
    ]
    cols = 2 if layout == "compact" else 4
    cell_w = (width - 2 * pad) / cols
    rows = math.ceil(len(items) / cols)
    height = 112 + rows * 58
    cells = []
    for index, (label, value) in enumerate(items):
        col, row = index % cols, index // cols
        x = pad + col * cell_w
        y = 93 + row * 58
        cells.append(f'<g class="metric m{index}"><text x="{x}" y="{y}" font-size="23" font-weight="600" fill="{colors["text"]}">{int(value):,}</text><text x="{x}" y="{y+19}" font-size="11" fill="{colors["muted"]}">{_esc(label)}</text></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc"><title id="title">GitHub public overview</title><desc id="desc">Public repository, stars, forks and followers metrics.</desc><style>text{{font-family:{FONT}}}.metric{{animation:fade .45s ease-out both}}@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}.m1{{animation-delay:.08s}}.m2{{animation-delay:.16s}}.m3{{animation-delay:.24s}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important}}}}</style><rect x="1" y="1" width="{width-2}" height="{height-2}" rx="10" fill="{colors['panel']}" stroke="{colors['border']}"/><path d="M1 42h{width-2}" stroke="{colors['border']}"/><text x="{pad}" y="26" font-size="13" fill="{colors['muted']}"><tspan fill="{colors['cyan']}">~ $ </tspan>github --public-overview</text>{"".join(cells)}</svg>'''


def responsive_picture(name: str, alt: str, base: str = "./assets/cards") -> str:
    lines = ["<picture>"]
    for layout, conditions in [
        ("compact", ["(max-width: 521px)", "(min-width: 768px) and (max-width: 809px)"]),
        ("medium", ["(min-width: 522px) and (max-width: 767px)", "(min-width: 810px) and (max-width: 1119px)"]),
    ]:
        dark_media = ", ".join(f"{condition} and (prefers-color-scheme: dark)" for condition in conditions)
        light_media = ", ".join(conditions)
        lines.append(f'  <source media="{dark_media}" srcset="{base}/{name}-{layout}-dark.svg">')
        lines.append(f'  <source media="{light_media}" srcset="{base}/{name}-{layout}-light.svg">')
    lines.append(f'  <source media="(prefers-color-scheme: dark)" srcset="{base}/{name}-wide-dark.svg">')
    lines.append(f'  <img src="{base}/{name}-wide-light.svg" alt="{_esc(alt)}" width="100%">')
    lines.append("</picture>")
    return "\n".join(lines)


def render_all(output_dir: Path, profile: dict[str, Any], stats: dict[str, Any], languages: list[dict[str, Any]], tools: list[str], activity: dict[str, Any], window_days: int = 730) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    generated: dict[str, str] = {}
    for theme in THEMES:
        for layout in WIDTHS:
            generated[f"terminal-{layout}-{theme}.svg"] = terminal_card(theme, layout, profile, activity)
            generated[f"stack-{layout}-{theme}.svg"] = stack_card(theme, layout, languages, tools, window_days)
            generated[f"overview-{layout}-{theme}.svg"] = overview_card(theme, layout, stats)
    # Remove obsolete outputs from the first, simpler generator so README paths are unambiguous.
    for old in ("terminal-dark.svg", "terminal-light.svg", "stats-dark.svg", "stats-light.svg"):
        (output_dir / old).unlink(missing_ok=True)
    for filename, content in generated.items():
        (output_dir / filename).write_text(content, encoding="utf-8")
    return generated
