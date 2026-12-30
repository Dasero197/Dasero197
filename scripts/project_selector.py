#!/usr/bin/env python3
"""Editorial project selection and domain classification."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

CATEGORY_RULES = [
    ("systems", "Systèmes & outils développeur", re.compile(
        r"\b(rust|cli|command.line|developer.tool|automation|tooling|linux|system|worker|nemo|desktop)\b", re.I)),
    ("ai-data", "IA & données", re.compile(
        r"\b(ai|artificial intelligence|machine learning|llm|whisper|speech|asr|data|geonames|big data|nlp)\b", re.I)),
    ("backend", "Backend & infrastructure", re.compile(
        r"\b(api|backend|fastapi|server|docker|postgres|postgresql|database|redis|infra|cloud|devops|payment)\b", re.I)),
    ("applications", "Applications & produits", re.compile(
        r"\b(mobile|flutter|dart|application|app|web|frontend|interface|ui|build_it)\b", re.I)),
]


def _parse_time(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _resume_project_descriptions(profile: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in profile.get("resume_projects", []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("website") or "").rstrip("/").lower()
        if url and "github.com/" in url:
            slug = url.split("github.com/", 1)[1].split("/", 2)
            if len(slug) >= 2:
                result[f"{slug[0]}/{slug[1]}"] = item.get("description", "")
                result[f"{slug[1]}"] = item.get("description", "")
    return result


def _category(repo: dict[str, Any]) -> tuple[str, str]:
    haystack = " ".join([
        str(repo.get("name", "")), str(repo.get("description", "")),
        " ".join(repo.get("topics") or []), str(repo.get("language", "")),
    ])
    for key, title, pattern in CATEGORY_RULES:
        if pattern.search(haystack):
            return key, title
    return "other", "Autres projets"


def select_projects(snapshot: dict[str, Any], profile: dict[str, Any], limit: int = 12) -> list[dict[str, Any]]:
    config = profile.get("projects") if isinstance(profile.get("projects"), dict) else {}
    username = str(profile.get("github_username") or snapshot.get("user", {}).get("login") or "Dasero197")
    raw_repos = snapshot.get("repositories", [])
    eligible = [
        repo for repo in raw_repos
        if isinstance(repo, dict)
        and not repo.get("private")
        and not repo.get("fork")
        and not repo.get("archived")
        and repo.get("full_name") != f"{username}/{username}"
        and repo.get("full_name") not in set(config.get("excluded", []))
    ]
    by_name = {repo.get("full_name"): repo for repo in eligible}
    by_short = {repo.get("name"): repo for repo in eligible}
    featured = config.get("featured", [])
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for identity in featured if isinstance(featured, list) else []:
        repo = by_name.get(identity) or by_short.get(identity)
        if repo and repo.get("full_name") not in seen:
            ordered.append(repo)
            seen.add(repo.get("full_name", ""))

    auto_discovery = config.get("auto_discovery", True)
    if auto_discovery:
        rest = sorted(
            (repo for repo in eligible if repo.get("full_name") not in seen),
            key=lambda repo: (
                -_parse_time(repo.get("pushed_at")),
                -int(repo.get("stars") or 0),
                str(repo.get("name", "")).lower(),
            ),
        )
        ordered.extend(rest)
    requested_limit = config.get("max_projects", limit)
    try:
        limit = max(1, min(int(requested_limit), 30))
    except (TypeError, ValueError):
        limit = 12

    descriptions = _resume_project_descriptions(profile)
    projects: list[dict[str, Any]] = []
    for repo in ordered[:limit]:
        full_name = repo.get("full_name", "")
        github_description = str(repo.get("description") or "").strip()
        resume_description = str(descriptions.get(full_name) or descriptions.get(repo.get("name", "")) or "").strip()
        generic_descriptions = {"open-source project", "open source project", "project", "repository", "my project"}
        description = resume_description if github_description.lower().rstrip(".") in generic_descriptions and resume_description else (github_description or resume_description)
        # Never show a bare project name with a generic placeholder. Use the CV description
        # when the GitHub repository itself has no description; otherwise omit it.
        if not description:
            continue
        category_id, category_title = _category({**repo, "description": description})
        latest = repo.get("latest_commit") or {}
        projects.append({
            **repo,
            "description": description,
            "category_id": category_id,
            "category_title": category_title,
            "featured": full_name in featured or repo.get("name") in featured,
            "latest_commit": latest if isinstance(latest, dict) else {},
        })
    return projects


def recent_activity(snapshot: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    rows = []
    for repo in snapshot.get("repositories", []):
        if not isinstance(repo, dict) or repo.get("private") or repo.get("fork") or repo.get("archived"):
            continue
        commit = repo.get("latest_commit") or {}
        if commit.get("message"):
            rows.append({
                "repo": repo.get("name", "repository"),
                "url": repo.get("url", ""),
                "message": commit.get("message", ""),
                "date": commit.get("date", ""),
                "commit_url": commit.get("url", ""),
            })
    rows.sort(key=lambda item: _parse_time(item.get("date")), reverse=True)
    return rows[:limit]


def language_shares(snapshot: dict[str, Any], window_days: int = 730) -> list[dict[str, Any]]:
    """Aggregate current language byte counts for non-fork repos pushed in the window.

    This is a snapshot of language composition in recently active repositories, not
    a historical count of lines written during the full window.
    """
    now = datetime.now(timezone.utc).timestamp()
    cutoff = now - max(1, window_days) * 86400
    totals: dict[str, int] = {}
    for repo in snapshot.get("repositories", []):
        if not isinstance(repo, dict) or repo.get("private") or repo.get("fork") or repo.get("archived"):
            continue
        if _parse_time(repo.get("pushed_at")) < cutoff:
            continue
        for language, size in (repo.get("languages") or {}).items():
            try:
                totals[str(language)] = totals.get(str(language), 0) + max(0, int(size))
            except (TypeError, ValueError):
                continue
    grand_total = sum(totals.values())
    if grand_total <= 0:
        return []
    return [
        {"name": name, "bytes": amount, "share": amount / grand_total}
        for name, amount in sorted(totals.items(), key=lambda item: (-item[1], item[0].lower()))[:12]
    ]


def _skill_inventory_terms(skill: dict[str, Any]) -> list[str]:
    """Extract technologies from Reactive Resume's free-text skill fields.

    The export may put a comma-separated inventory in ``proficiency`` rather than
    in ``keywords``. Category labels such as ``Architecture & Patterns`` are not
    themselves tools and are intentionally not emitted as stack technologies.
    """
    import re

    values: list[str] = []
    raw_keywords = skill.get("keywords") or []
    if isinstance(raw_keywords, list):
        values.extend(str(value).strip() for value in raw_keywords if str(value).strip())
    proficiency = str(skill.get("proficiency") or "").strip()
    if proficiency:
        if re.search(r"[,;•]", proficiency):
            values.extend(part.strip() for part in re.split(r"\s*[,;•]\s*", proficiency) if part.strip())
        elif proficiency.lower() not in {"beginner", "novice", "intermediate", "proficient", "advanced", "expert"}:
            values.append(proficiency)
    return values


def technology_tools(profile: dict[str, Any], projects: list[dict[str, Any]]) -> list[str]:
    """Return a concise, CV-grounded toolchain ordered by technical relevance."""
    skills = [item for item in profile.get("skills", []) if isinstance(item, dict)]
    priority = (
        "langages de programmation",
        "frameworks",
        "devops",
        "bases de données",
        "ia appliquée",
        "mobile",
        "architecture",
        "internet et réseaux",
    )
    def rank(skill: dict[str, Any]) -> int:
        name = str(skill.get("name") or "").lower()
        return next((i for i, token in enumerate(priority) if token in name), len(priority))
    skills.sort(key=rank)

    values: list[str] = []
    seen: set[str] = set()
    for skill in skills:
        for candidate in _skill_inventory_terms(skill):
            normalized = candidate.strip()
            if normalized and normalized.casefold() not in seen:
                values.append(normalized)
                seen.add(normalized.casefold())
    # Ensure public repository languages are represented when absent from the CV list.
    for repo in projects:
        language = str(repo.get("language") or "").strip()
        if language and language.casefold() not in seen:
            values.append(language)
            seen.add(language.casefold())
    return values[:18]
