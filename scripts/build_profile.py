#!/usr/bin/env python3
"""Generate the profile README and responsive SVG cards from CV + public GitHub data."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import catalog
import github_api
import project_selector
import render_cards

ROOT = Path(__file__).resolve().parents[1]
PROFILE_PATH = ROOT / "profile.public.json"
CATALOG_PATH = ROOT / "cv" / "catalog.public.json"
TEMPLATE_PATH = ROOT / "README.template.md"
README_PATH = ROOT / "README.md"
CARDS_PATH = ROOT / "assets" / "cards"


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(f"Required file not found: {path.relative_to(ROOT)}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path.relative_to(ROOT)}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.relative_to(ROOT)}")
    return value


def _date_label(value: str) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        local = parsed.astimezone(timezone.utc)
        months = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
        return f"{local.day:02d} {months[local.month - 1]} {local.year}"
    except ValueError:
        return value[:10]


def _md(value: Any) -> str:
    return str(value or "").replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").strip()


def _links(profile: dict[str, Any]) -> str:
    values = []
    seen = set()
    for item in profile.get("links", []):
        if not isinstance(item, dict):
            continue
        label = _md(item.get("label"))
        url = str(item.get("url") or "").strip()
        if label.casefold() in {"github", "instagram"}:
            continue
        safe_url = url.startswith(("https://", "http://")) or (
            url.startswith("mailto:") and re.fullmatch(r"mailto:[^\s<>@]+@[^\s<>@]+", url)
        )
        if label and safe_url and url not in seen:
            # The links placeholder is inside a raw HTML paragraph in the template.
            # Emit real HTML anchors so GitHub renders a clickable label, not Markdown.
            values.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>')
            seen.add(url)
    # The email address is only the mailto destination; the visible label stays "E-mail".
    return "<br>\n".join(values)

def _about(profile: dict[str, Any]) -> str:
    parts = [str(value).strip() for value in profile.get("about", []) if str(value).strip()]
    if not parts:
        return ""
    return "\n\n".join(parts)



def _description_parts(value: Any) -> list[str]:
    """Split rich-text bullets exported as plain text without destroying punctuation."""
    text = str(value or "").replace("\r", "\n").strip()
    if not text:
        return []
    parts = re.split(r"\s*[•●▪]\s*|\n+", text)
    return [re.sub(r"\s+", " ", part).strip(" ;\t") for part in parts if part.strip(" ;\t")]


def _projects_section(projects: list[dict[str, Any]]) -> str:
    if not projects:
        return ""
    groups: dict[str, list[dict[str, Any]]] = {}
    order = ["systems", "ai-data", "backend", "applications", "other"]
    for project in projects:
        groups.setdefault(project["category_id"], []).append(project)
    output = []
    for category in order:
        members = groups.get(category, [])
        if not members:
            continue
        output.append(f"### {members[0]['category_title']}\n")
        for project in members:
            name = _md(project.get("display_name") or project.get("name"))
            url = project.get("url", "")
            parts = _description_parts(project.get("description"))
            description = parts[0] if parts else ""
            language = _md(project.get("language"))
            stars = int(project.get("stars") or 0)
            forks = int(project.get("forks") or 0)
            meta = [language] if language else []
            meta.append(f"{stars} star" if stars == 1 else f"{stars} stars")
            meta.append(f"{forks} fork" if forks == 1 else f"{forks} forks")
            marker = " · *À la une*" if project.get("featured") else ""
            output.append(f"- [**{name}**]({url}){marker} — {description}  ")
            for feature in parts[1:]:
                output.append(f"  - {feature}  ")
            output.append(f"  <sub>{' · '.join(meta)}</sub>")
            output.append("")
    return "\n".join(output).strip()

def _activity_section(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    output = []
    for row in rows:
        date = _date_label(row.get("date", ""))
        name = _md(row.get("repo"))
        message = _md(row.get("message"))
        url = row.get("commit_url") or row.get("url")
        repo_url = row.get("url")
        repo_link = f"[{name}]({repo_url})" if repo_url else name
        commit_link = f"[{message}]({url})" if url else message
        output.append(f"- `{date}` · {repo_link} · {commit_link}")
    return "\n".join(output)


def _experience_entry(item: dict[str, Any], show_details: bool = True) -> list[str]:
    title = _md(item.get("position") or "Expérience")
    company = _md(item.get("company"))
    period = _md(item.get("period"))
    heading = f"**{title}** — {company}" if company else f"**{title}**"
    if period:
        heading += f" · <sub>{period}</sub>"
    output = [heading]

    parts = _description_parts(item.get("description"))
    if parts:
        output.append("")
        output.append(parts[0])
        details = parts[1:]
        if details and show_details:
            output.extend(["", "<details>", "<summary>Responsabilités et réalisations</summary>", ""])
            output.extend(f"- {part}" for part in details)
            output.extend(["", "</details>"])
        elif details:
            output.extend(["", *(f"- {part}" for part in details)])
    for role in item.get("roles", []):
        role_title = _md(role.get("position"))
        role_period = _md(role.get("period"))
        role_desc = _md(role.get("description"))
        if role_title or role_desc:
            line = f"- **{role_title}**" if role_title else "-"
            if role_period:
                line += f" · {role_period}"
            if role_desc:
                line += f" — {role_desc}"
            output.append(line)
    return output


def _experience_section(profile: dict[str, Any]) -> str:
    items = [item for item in profile.get("experience", []) if isinstance(item, dict)]
    if not items:
        return ""
    visible_count = 4
    output: list[str] = []
    for index, item in enumerate(items[:visible_count]):
        if index:
            output.append("")
        output.extend(_experience_entry(item, show_details=True))
    older = items[visible_count:]
    if older:
        output.extend(["", "<details>", f"<summary>Expériences antérieures et stages ({len(older)})</summary>", ""])
        for index, item in enumerate(older):
            if index:
                output.append("")
            output.extend(_experience_entry(item, show_details=False))
        output.extend(["", "</details>"])
    return "\n".join(output)

def _education_section(profile: dict[str, Any]) -> str:
    output = []
    for item in profile.get("education", []):
        heading = " — ".join(filter(None, [_md(item.get("degree")), _md(item.get("area")), _md(item.get("school"))]))
        details = " · ".join(filter(None, [_md(item.get("period")), _md(item.get("grade"))]))
        if heading:
            output.append(f"- **{heading}**" + (f" · <sub>{details}</sub>" if details else ""))
            if item.get("description"):
                output.append(f"  {_md(item['description'])}")
    return "\n".join(output)


def _certifications_section(profile: dict[str, Any]) -> str:
    output = []
    for item in profile.get("certifications", []):
        title = _md(item.get("title"))
        issuer = _md(item.get("issuer"))
        date = _md(item.get("date"))
        website = str(item.get("website") or "").strip()
        if title:
            title_text = f"[**{title}**]({website})" if website.startswith(("https://", "http://")) else f"**{title}**"
            detail = " · ".join(value for value in (issuer, date) if value)
            output.append(f"- {title_text}" + (f" — {detail}" if detail else ""))
    return "\n".join(output)

def _skill_terms(item: dict[str, Any]) -> tuple[list[str], str]:
    keywords = item.get("keywords", [])
    terms = [_md(value) for value in keywords if _md(value)] if isinstance(keywords, list) else []
    proficiency = _md(item.get("proficiency"))
    level = ""
    if proficiency:
        # Some Reactive Resume exports use the free-text proficiency field as the
        # actual technology inventory. Treat comma/semicolon-separated content as terms.
        if re.search(r"[,;•]", proficiency):
            terms.extend(part.strip() for part in re.split(r"\s*[,;•]\s*", proficiency) if part.strip())
        elif proficiency.lower() in {"beginner", "novice", "intermediate", "proficient", "advanced", "expert"}:
            level = proficiency
        elif proficiency.lower() not in {term.lower() for term in terms}:
            terms.append(proficiency)
    clean: list[str] = []
    seen: set[str] = set()
    for term in terms:
        term = _md(term).strip(" ,;.")
        if term and term.lower() not in seen:
            clean.append(term)
            seen.add(term.lower())
    return clean, level


def _skills_section(profile: dict[str, Any]) -> str:
    rows = ["| Domaine | Technologies, méthodes et pratiques |", "|---|---|"]
    for item in profile.get("skills", []):
        if not isinstance(item, dict):
            continue
        name = _md(item.get("name"))
        if not name:
            continue
        terms, level = _skill_terms(item)
        content = " · ".join(terms) if terms else "—"
        if level:
            content += f" <sub>({level})</sub>"
        rows.append(f"| **{name}** | {content} |")
    if len(rows) <= 2:
        return ""
    return "<details>\n<summary>Afficher l’inventaire détaillé des compétences</summary>\n\n" + "\n".join(rows) + "\n\n</details>"

def _awards_section(profile: dict[str, Any]) -> str:
    rows = []
    for item in profile.get("awards", []):
        title = _md(item.get("title"))
        if not title:
            continue
        details = " · ".join(value for value in (_md(item.get("awarder")), _md(item.get("date"))) if value)
        rows.append(f"- **{title}**" + (f" — {details}" if details else ""))
    return "\n".join(rows)


def _publications_section(profile: dict[str, Any]) -> str:
    rows = []
    for item in profile.get("publications", []):
        title = _md(item.get("title"))
        if not title:
            continue
        details = " · ".join(value for value in (_md(item.get("publisher")), _md(item.get("date"))) if value)
        rows.append(f"- **{title}**" + (f" — {details}" if details else ""))
    return "\n".join(rows)


def _spoken_languages(profile: dict[str, Any]) -> str:
    output = []
    for item in profile.get("spoken_languages", []):
        language, fluency = _md(item.get("language")), _md(item.get("fluency"))
        if language:
            output.append(f"`{language}`" + (f" — {fluency}" if fluency else ""))
    return " · ".join(output)


def _github_stats_card() -> str:
    return render_cards.responsive_picture(
        "overview", "Vue d’ensemble GitHub publique : dépôts, étoiles, forks et abonnés"
    )


def _replace_template(template: str, values: dict[str, str]) -> str:
    output = template
    optional_keys = (
        "about", "stack", "projects", "activity", "experience", "education",
        "certifications", "spoken_languages", "skills", "awards", "publications", "cv",
    )
    for key in optional_keys:
        pattern = rf"<!-- OPTIONAL:{key} -->.*?<!-- END:{key} -->\n?"
        if not values.get(key, "").strip():
            output = re.sub(pattern, "", output, flags=re.S)
        else:
            output = re.sub(rf"<!-- OPTIONAL:{key} -->\n?", "", output)
            output = re.sub(rf"<!-- END:{key} -->\n?", "", output)
    for key, value in values.items():
        output = output.replace("{{" + key + "}}", value)
    leftovers = [part.split("}}", 1)[0] for part in output.split("{{")[1:]]
    if leftovers:
        raise ValueError("Unresolved README template token(s): " + ", ".join(leftovers))
    output = "\n".join(line.rstrip() for line in output.splitlines())
    output = output.replace("\n\n\n", "\n\n")
    return output.strip() + "\n"


def build(offline_data: str | None = None) -> dict[str, Any]:
    profile = _load_json(PROFILE_PATH)
    username = str(profile.get("github_username") or "Dasero197")
    window_days = int(profile.get("stack_window_days") or 730)
    snapshot = github_api.load_offline_snapshot(offline_data) if offline_data else github_api.fetch_snapshot(username, window_days=window_days)
    projects = project_selector.select_projects(snapshot, profile)
    languages = project_selector.language_shares(snapshot, window_days)
    tools = project_selector.technology_tools(profile, projects)
    activity = project_selector.recent_activity(snapshot)
    latest = project_selector.latest_public_activity(snapshot, username)
    stars_total = sum(int(repo.get("stars") or 0) for repo in snapshot.get("repositories", []) if not repo.get("fork") and not repo.get("private"))
    public_repos = [repo for repo in snapshot.get("repositories", []) if not repo.get("private") and not repo.get("fork") and not repo.get("archived")]
    user_data = snapshot.get("user") or {}
    public_repo_count = user_data.get("public_repos")
    if public_repo_count is None:
        public_repo_count = sum(1 for repo in snapshot.get("repositories", []) if not repo.get("private"))
    stats = {
        "repositories": int(public_repo_count),
        "stars": stars_total,
        "forks": sum(int(repo.get("forks") or 0) for repo in public_repos),
        "followers": int(user_data.get("followers") or 0),
    }
    activity_card = {
        "repo": latest.get("repo", ""),
        "full_name": latest.get("full_name", ""),
        "message": latest.get("message", ""),
        "sha": latest.get("sha", ""),
        "date": latest.get("date", ""),
        "stars_total": stars_total,
        "public_repos": int(public_repo_count),
        "followers": int(user_data.get("followers") or 0),
        "github_username": str(user_data.get("login") or username),
    }
    cards = render_cards.render_all(CARDS_PATH, profile, stats, languages, tools, activity_card, window_days)

    cv_catalog = catalog.load_catalog(CATALOG_PATH, ROOT)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    categories = _projects_section(projects)
    values = {
        "terminal": render_cards.responsive_picture("terminal", "Animated command-line session showing identity, current focus and latest public development activity"),
        "stack": render_cards.responsive_picture("stack", "Répartition des langages dans les dépôts publics actifs et technologies du CV"),
        "overview": _github_stats_card(),
        "links": _links(profile),
        "about": _about(profile),
        "projects": categories,
        "activity": _activity_section(activity),
        "experience": _experience_section(profile),
        "education": _education_section(profile),
        "certifications": _certifications_section(profile),
        "spoken_languages": _spoken_languages(profile),
        "skills": _skills_section(profile),
        "awards": _awards_section(profile),
        "publications": _publications_section(profile),
        "cv_intro": catalog.render_intro(cv_catalog),
        "cv_table": catalog.render_table(cv_catalog),
        "cv": "\n\n".join(part for part in (catalog.render_intro(cv_catalog), catalog.render_table(cv_catalog)) if part),
        "visitor_counter": (
            f'<img height="18" alt="Profile views" src="https://komarev.com/ghpvc/?username={username}&style=flat-square&color=6e7681">'
        ),
        "build_timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    # Optional sections disappear cleanly when the CV has no visible data.
    for section_key in ("about", "projects", "activity", "experience", "education", "certifications", "spoken_languages", "skills", "awards", "publications", "cv_intro", "cv_table", "cv"):
        values[section_key] = values[section_key] or ""
    readme = _replace_template(template, values)
    README_PATH.write_text(readme, encoding="utf-8")
    return {
        "readme_changed": True,
        "repositories_seen": len(snapshot.get("repositories", [])),
        "projects_selected": [project.get("full_name") for project in projects],
        "stats": stats,
        "languages": [{"name": item["name"], "share_percent": round(item["share"] * 100, 1)} for item in languages],
        "tools_detected": tools,
        "cards_generated": sorted(cards),
        "catalog_documents": len(cv_catalog.get("documents", [])),
        "build_timestamp": values["build_timestamp"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-data", help="Build from a local GitHub snapshot JSON for tests/previews")
    args = parser.parse_args(argv)
    try:
        result = build(args.offline_data)
    except (ValueError, OSError, github_api.GitHubAPIError, catalog.CatalogError) as error:
        print(f"build_profile: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
