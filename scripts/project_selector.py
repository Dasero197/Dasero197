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
        r"\b(api|backend|fastapi|server|docker|postgres|postgresql|database|redis|infra|cloud|devops|payment|paiements?|fedapay)\b", re.I)),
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


def _normalized_project_name(value: Any) -> str:
    """Normalize package/repository names for conservative cross-registry matching."""
    return re.sub(r"[-_.]+", "", str(value or "")).casefold()


def _resume_project_descriptions(profile: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in profile.get("resume_projects", []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("website") or "").rstrip("/")
        description = str(item.get("description") or "").strip()
        if not url or not description:
            continue
        if "github.com/" in url.lower():
            slug = url.split("github.com/", 1)[1].split("/", 2)
            if len(slug) >= 2:
                result[f"{slug[0]}/{slug[1]}"] = description
                result[slug[1]] = description
                result[f"normalized:{_normalized_project_name(slug[1])}"] = description
        else:
            # Reactive Resume may link a published Python package rather than its
            # source repository. Match PyPI's package slug to an identical repo name.
            from urllib.parse import unquote, urlsplit
            parsed = urlsplit(url)
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if parsed.netloc.lower() in {"pypi.org", "www.pypi.org"} and len(parts) == 2 and parts[0] == "project":
                result[f"normalized:{_normalized_project_name(parts[1])}"] = description
    return result


def _resume_project_labels(profile: dict[str, Any]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for item in profile.get("resume_projects", []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        label = name.split("|", 1)[0].strip()
        url = str(item.get("website") or "").rstrip("/")
        if "github.com/" in url.lower():
            slug = url.split("github.com/", 1)[1].split("/", 2)
            if len(slug) >= 2:
                labels[f"normalized:{_normalized_project_name(slug[1])}"] = label
        else:
            from urllib.parse import unquote, urlsplit
            parsed = urlsplit(url)
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if parsed.netloc.lower() in {"pypi.org", "www.pypi.org"} and len(parts) == 2 and parts[0] == "project":
                labels[f"normalized:{_normalized_project_name(parts[1])}"] = label
    return labels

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
    labels = _resume_project_labels(profile)
    projects: list[dict[str, Any]] = []
    for repo in ordered[:limit]:
        full_name = repo.get("full_name", "")
        github_description = str(repo.get("description") or "").strip()
        normalized_key = f"normalized:{_normalized_project_name(repo.get('name', ''))}"
        resume_description = str(descriptions.get(full_name) or descriptions.get(repo.get("name", "")) or descriptions.get(normalized_key) or "").strip()
        display_name = str(labels.get(normalized_key) or repo.get("name", "")).strip()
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
            "display_name": display_name,
            "category_id": category_id,
            "category_title": category_title,
            "featured": full_name in featured or repo.get("name") in featured,
            "latest_commit": latest if isinstance(latest, dict) else {},
        })
    return projects


def latest_public_activity(snapshot: dict[str, Any], username: str = "") -> dict[str, Any]:
    """Choose the most recently worked-on owned public repository for the terminal card.

    Selection uses the latest commit timestamp returned by GitHub. If commit metadata
    is unavailable for every candidate, fall back to the most recently pushed eligible
    repository, but do not invent a commit message or SHA. The profile README repository
    is excluded to avoid the card selecting itself after each profile update.
    """
    excluded_profile_repo = f"{username}/{username}".casefold() if username else ""
    candidates = []
    for repo in snapshot.get("repositories", []):
        if not isinstance(repo, dict):
            continue
        if repo.get("private") or repo.get("fork") or repo.get("archived"):
            continue
        full_name = str(repo.get("full_name") or "")
        if excluded_profile_repo and full_name.casefold() == excluded_profile_repo:
            continue
        candidates.append(repo)

    committed = []
    for repo in candidates:
        commit = repo.get("latest_commit") or {}
        if not isinstance(commit, dict) or not str(commit.get("message") or "").strip():
            continue
        committed.append((
            _parse_time(commit.get("date")) or _parse_time(repo.get("pushed_at")),
            _parse_time(repo.get("pushed_at")),
            repo,
            commit,
        ))

    if committed:
        _, _, repo, commit = max(committed, key=lambda item: (item[0], item[1]))
        return {
            "repo": str(repo.get("name") or ""),
            "full_name": str(repo.get("full_name") or ""),
            "message": str(commit.get("message") or "").splitlines()[0],
            "sha": str(commit.get("sha") or ""),
            "date": str(commit.get("date") or ""),
            "commit_url": str(commit.get("url") or ""),
        }

    if candidates:
        repo = max(candidates, key=lambda item: _parse_time(item.get("pushed_at")))
        return {
            "repo": str(repo.get("name") or ""),
            "full_name": str(repo.get("full_name") or ""),
            "message": "",
            "sha": "",
            "date": str(repo.get("pushed_at") or ""),
            "commit_url": "",
        }
    return {}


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
                "sha": commit.get("sha", ""),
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
