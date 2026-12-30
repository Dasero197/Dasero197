#!/usr/bin/env python3
"""Read-only GitHub REST client for public profile data (stdlib only)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

API = "https://api.github.com"
USER_AGENT = "Dasero197-profile-builder/2.0"


class GitHubAPIError(RuntimeError):
    pass


def _request(url: str, token: str | None = None, retries: int = 3) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    token = token or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            if error.code in (403, 429) and "rate limit" in body.lower():
                raise GitHubAPIError(
                    "GitHub API rate limit reached. Set GITHUB_TOKEN locally and retry."
                ) from error
            if error.code >= 500 and attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise GitHubAPIError(f"GitHub API returned HTTP {error.code}: {body[:400]}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise GitHubAPIError(f"Could not reach GitHub API: {error}") from error
    raise GitHubAPIError("GitHub API request failed after retries")


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def fetch_user(username: str, token: str | None = None) -> dict[str, Any]:
    """Fetch public account metadata only; never request private contribution data."""
    data = _request(f"{API}/users/{urllib.parse.quote(username)}", token)
    return {
        "login": data.get("login", username),
        "name": data.get("name") or data.get("login", username),
        "public_repos": int(data.get("public_repos") or 0),
        "public_gists": int(data.get("public_gists") or 0),
        "followers": int(data.get("followers") or 0),
        "following": int(data.get("following") or 0),
        "avatar_url": data.get("avatar_url", ""),
        "blog": data.get("blog", ""),
        "html_url": data.get("html_url", f"https://github.com/{username}"),
    }


def fetch_repositories(username: str, token: str | None = None, max_pages: int = 3) -> list[dict[str, Any]]:
    """Fetch owned public repositories; forks remain available for exclusion/reporting."""
    repositories: list[dict[str, Any]] = []
    for page in range(1, max_pages + 1):
        url = (
            f"{API}/users/{urllib.parse.quote(username)}/repos"
            f"?type=owner&sort=pushed&direction=desc&per_page=100&page={page}"
        )
        batch = _request(url, token)
        if not isinstance(batch, list) or not batch:
            break
        repositories.extend(batch)
        if len(batch) < 100:
            break
    return repositories


def fetch_languages(full_name: str, token: str | None = None) -> dict[str, int]:
    owner, name = full_name.split("/", 1)
    data = _request(f"{API}/repos/{owner}/{name}/languages", token)
    return {str(key): int(value) for key, value in data.items() if isinstance(value, int)}


def fetch_topics(full_name: str, token: str | None = None) -> list[str]:
    owner, name = full_name.split("/", 1)
    data = _request(f"{API}/repos/{owner}/{name}/topics", token)
    return [str(item) for item in data.get("names", [])]


def fetch_latest_commit(full_name: str, token: str | None = None) -> dict[str, Any]:
    owner, name = full_name.split("/", 1)
    try:
        data = _request(f"{API}/repos/{owner}/{name}/commits?per_page=1", token)
    except GitHubAPIError:
        return {}
    if not isinstance(data, list) or not data:
        return {}
    item = data[0]
    commit = item.get("commit", {})
    author = commit.get("author", {}) or commit.get("committer", {})
    return {
        "sha": item.get("sha", "")[:8],
        "message": (commit.get("message") or "").splitlines()[0][:180],
        "date": author.get("date", ""),
        "url": item.get("html_url", ""),
    }


def fetch_snapshot(username: str, token: str | None = None, window_days: int = 730) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    user = fetch_user(username, token)
    raw_repos = fetch_repositories(username, token)
    authenticated = bool(token or os.environ.get("GITHUB_TOKEN"))
    language_limit = 80 if authenticated else 30
    topics_limit = 30 if authenticated else 10
    commit_limit = 20 if authenticated else 10
    repos: list[dict[str, Any]] = []
    window_start = now - timedelta(days=window_days)
    for index, raw in enumerate(raw_repos):
        full_name = raw.get("full_name") or f"{username}/{raw.get('name', '')}"
        pushed = parse_datetime(raw.get("pushed_at"))
        is_active = bool(pushed and pushed >= window_start)
        repo: dict[str, Any] = {
            "name": raw.get("name", ""),
            "full_name": full_name,
            "description": raw.get("description") or "",
            "url": raw.get("html_url") or f"https://github.com/{full_name}",
            "stars": int(raw.get("stargazers_count") or 0),
            "forks": int(raw.get("forks_count") or 0),
            "language": raw.get("language") or "",
            "pushed_at": raw.get("pushed_at") or "",
            "created_at": raw.get("created_at") or "",
            "default_branch": raw.get("default_branch") or "main",
            "fork": bool(raw.get("fork")),
            "archived": bool(raw.get("archived")),
            "private": bool(raw.get("private")),
            "topics": [],
            "languages": {},
            "latest_commit": {},
        }
        if not repo["private"] and not repo["fork"] and is_active and index < language_limit:
            repo["languages"] = fetch_languages(full_name, token)
        repos.append(repo)

    # Topic calls are limited to non-fork, non-archived repositories that may be shown.
    topic_candidates = [repo for repo in repos if not repo["private"] and not repo["fork"] and not repo["archived"]]
    for repo in topic_candidates[:topics_limit]:
        repo["topics"] = fetch_topics(repo["full_name"], token)

    # Recent activity for a bounded shortlist, avoiding a request for every repository.
    candidates = sorted(
        (item for item in repos if not item["private"] and not item["fork"] and not item["archived"]),
        key=lambda item: item.get("pushed_at", ""),
        reverse=True,
    )[:commit_limit]
    for repo in candidates:
        repo["latest_commit"] = fetch_latest_commit(repo["full_name"], token)

    return {
        "generated_at": now.isoformat(),
        "window_days": window_days,
        "user": user,
        "repositories": repos,
    }


def load_offline_snapshot(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("repositories"), list):
        raise ValueError("Offline snapshot must be a JSON object with a 'repositories' array")
    data.setdefault("user", {})
    data.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
    return data
