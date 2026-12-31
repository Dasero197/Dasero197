#!/usr/bin/env python3
"""Import a Reactive Resume JSON export into the public GitHub profile data.

The original Reactive Resume export is the single authoring source. This script
creates a curated, privacy-filtered ``profile.public.json`` consumed by the
profile README generator. It never modifies or copies the source export.

Usage:
    python3 scripts/import_reactive_resume.py /path/to/reactive-resume.json
    python3 scripts/import_reactive_resume.py /path/to/reactive-resume.json --check

Only Python's standard library is required.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "profile.public.json"
DEFAULT_GITHUB_USERNAME = "Dasero197"
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+\d{1,3}[\s().-]*)?(?:\d[\s().-]*){8,13}\d(?!\w)")


class _TextExtractor(HTMLParser):
    """Convert Reactive Resume rich-text HTML into readable plain text."""

    BLOCK_TAGS = {
        "address", "article", "blockquote", "br", "dd", "div", "dl", "dt",
        "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "ol", "p",
        "pre", "section", "ul",
    }
    SUPPRESSED_TAGS = {"script", "style", "iframe", "object", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.suppressed = 0
        self.list_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self.SUPPRESSED_TAGS:
            self.suppressed += 1
            return
        if self.suppressed:
            return
        if tag in {"ul", "ol"}:
            self.list_depth += 1
        if tag == "li":
            self._newline()
            self.parts.append("• ")
        elif tag in self.BLOCK_TAGS:
            self._newline()

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SUPPRESSED_TAGS:
            self.suppressed = max(0, self.suppressed - 1)
            return
        if self.suppressed:
            return
        if tag in {"ul", "ol"}:
            self.list_depth = max(0, self.list_depth - 1)
        if tag in self.BLOCK_TAGS:
            self._newline()

    def handle_data(self, data: str) -> None:
        if not self.suppressed:
            self.parts.append(data)

    def _newline(self) -> None:
        if self.parts and not self.parts[-1].endswith("\n"):
            self.parts.append("\n")

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [re.sub(r"[\t\xa0 ]+", " ", line).strip() for line in raw.splitlines()]
        result = "\n".join(line for line in lines if line).strip()
        # Also redact recognizable contact details accidentally embedded in rich text.
        result = EMAIL_RE.sub("", result)
        result = PHONE_RE.sub("", result)
        result = re.sub(r"[ \t]{2,}", " ", result)
        result = re.sub(r" *\n *", "\n", result)
        return result.strip()


def plain_text(value: Any) -> str:
    """Return safe display text, stripping HTML markup and non-visible content."""
    if not isinstance(value, str) or not value.strip():
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
        parser.close()
        result = parser.text()
    except Exception:
        # Be conservative on malformed rich text: remove tags rather than emitting HTML.
        result = re.sub(r"<[^>]*>", " ", html.unescape(value))
        result = re.sub(r"\s+", " ", result).strip()
    return result


def public_url(value: Any) -> str:
    """Accept only ordinary public HTTP(S) URLs; reject mailto and embedded credentials."""
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not value:
        return ""
    try:
        parts = urlsplit(value)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            return ""
        if parts.username or parts.password:
            return ""
        host = parts.hostname.lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
            return ""
        # Drop query strings and fragments: public profile URLs should not leak tracking
        # parameters, one-time tokens, or private UI state.
        return urlunsplit((parts.scheme.lower(), parts.netloc, parts.path, "", ""))
    except ValueError:
        return ""


def _website(item: dict[str, Any]) -> str:
    website = item.get("website")
    if isinstance(website, dict):
        return public_url(website.get("url"))
    return public_url(website)


def _visible_items(section: Any) -> list[dict[str, Any]]:
    if not isinstance(section, dict) or section.get("hidden") is True:
        return []
    items = section.get("items", [])
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict) and item.get("hidden") is not True]


def _section_items(resume: dict[str, Any], section_name: str) -> list[dict[str, Any]]:
    """Read the built-in section and matching custom sections in source order."""
    sections = resume.get("sections")
    section = sections.get(section_name) if isinstance(sections, dict) else None
    items = _visible_items(section)

    custom_sections = resume.get("customSections", [])
    if isinstance(custom_sections, list):
        for custom in custom_sections:
            if not isinstance(custom, dict) or custom.get("type") != section_name:
                continue
            items.extend(_visible_items(custom))
    return items


def _field(item: dict[str, Any], key: str) -> str:
    return plain_text(item.get(key))


def _date_label(item: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = _field(item, key)
        if value:
            return value
    return ""


def _experience(resume: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _section_items(resume, "experience"):
        company = _field(item, "company")
        position = _field(item, "position")
        description = _field(item, "description")
        roles = []
        raw_roles = item.get("roles", [])
        if isinstance(raw_roles, list):
            for role in raw_roles:
                if not isinstance(role, dict):
                    continue
                entry = {
                    "position": _field(role, "position"),
                    "period": _field(role, "period"),
                    "description": _field(role, "description"),
                }
                if any(entry.values()):
                    roles.append(entry)
        entry = {
            "company": company,
            "company_description": _field(item, "companyDescription"),
            "position": position,
            "period": _date_label(item, ("period",)),
            "description": description,
            "website": _website(item),
            "roles": roles,
        }
        if company or position or description or roles:
            out.append(entry)
    return out


def _education(resume: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _section_items(resume, "education"):
        entry = {
            "school": _field(item, "school"),
            "degree": _field(item, "degree"),
            "area": _field(item, "area"),
            "grade": _field(item, "grade"),
            "period": _date_label(item, ("period",)),
            "description": _field(item, "description"),
            "website": _website(item),
        }
        if any(entry.values()):
            out.append(entry)
    return out


def _certifications(resume: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _section_items(resume, "certifications"):
        entry = {
            "title": _field(item, "title"),
            "issuer": _field(item, "issuer"),
            "date": _date_label(item, ("date",)),
            "description": _field(item, "description"),
            "website": _website(item),
        }
        if any(entry.values()):
            out.append(entry)
    return out


def _skills(resume: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _section_items(resume, "skills"):
        name = _field(item, "name")
        keywords = item.get("keywords", [])
        if not isinstance(keywords, list):
            keywords = []
        clean_keywords = list(dict.fromkeys(plain_text(value) for value in keywords if plain_text(value)))
        entry = {
            "name": name,
            "proficiency": _field(item, "proficiency"),
            "keywords": clean_keywords,
        }
        if name or clean_keywords:
            out.append(entry)
    return out


def _spoken_languages(resume: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in _section_items(resume, "languages"):
        entry = {
            "language": _field(item, "language"),
            "fluency": _field(item, "fluency"),
        }
        if any(entry.values()):
            out.append(entry)
    return out


def _resume_projects(resume: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in _section_items(resume, "projects"):
        entry = {
            "name": _field(item, "name"),
            "period": _field(item, "period"),
            "description": _field(item, "description"),
            "website": _website(item),
        }
        if any(entry.values()):
            out.append(entry)
    return out


def _simple_items(resume: dict[str, Any], section_name: str, fields: tuple[str, ...]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in _section_items(resume, section_name):
        entry = {field: _field(item, field) for field in fields}
        website = _website(item)
        if website:
            entry["website"] = website
        if any(entry.values()):
            out.append(entry)
    return out


def _links(resume: dict[str, Any], github_username: str, existing: Any) -> list[dict[str, str]]:
    """Collect useful public links and the e-mail explicitly used for contact.

    GitHub is already the host of this profile, so it is not repeated. Instagram
    is intentionally not carried forward from the legacy README. Phone numbers
    remain excluded from public profile output.
    """
    candidates: list[tuple[str, str]] = []
    basics = resume.get("basics") if isinstance(resume.get("basics"), dict) else {}

    website = basics.get("website")
    if isinstance(website, dict):
        url = public_url(website.get("url"))
        label = plain_text(website.get("label")) or "Website"
        if url:
            candidates.append((label, url))

    email = str(basics.get("email") or "").strip()
    if email and EMAIL_RE.fullmatch(email):
        candidates.append(("E-mail", f"mailto:{email}"))

    for item in _section_items(resume, "profiles"):
        url = _website(item)
        label = _field(item, "network") or _field(item, "username")
        if label.casefold() in {"github", "instagram"}:
            continue
        if url and label:
            candidates.append((label, url))

    if isinstance(existing, list):
        for item in existing:
            if not isinstance(item, dict):
                continue
            label = plain_text(item.get("label"))
            if label.casefold() in {"github", "instagram"}:
                continue
            raw_url = str(item.get("url") or "").strip()
            url = public_url(raw_url)
            if raw_url.startswith("mailto:"):
                address = raw_url[7:]
                url = raw_url if EMAIL_RE.fullmatch(address) else ""
            if url and label:
                candidates.append((label, url))

    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for label, url in candidates:
        if url not in seen:
            seen.add(url)
            result.append({"label": label, "url": url})
    return result

def extract_public_profile(
    resume: dict[str, Any],
    existing_profile: dict[str, Any] | None = None,
    github_username: str | None = None,
) -> dict[str, Any]:
    """Create the public projection while retaining GitHub-specific project rules.

    Deliberately excluded from the output: phone, exact location, picture,
    custom fields, references, interests, metadata/notes, hidden sections/items,
    and all unknown Reactive Resume properties. Recognizable e-mail addresses and
    phone numbers embedded in rich-text fields are redacted as an extra safeguard.
    """
    if not isinstance(resume, dict) or not isinstance(resume.get("basics"), dict):
        raise ValueError("Input is not a Reactive Resume export: expected a 'basics' object.")

    existing = existing_profile if isinstance(existing_profile, dict) else {}
    username = (github_username or existing.get("github_username") or DEFAULT_GITHUB_USERNAME).strip()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", username):
        raise ValueError(f"Invalid GitHub username: {username!r}")

    basics = resume["basics"]
    summary_obj = resume.get("summary")
    if isinstance(summary_obj, dict):
        summary = "" if summary_obj.get("hidden") is True else plain_text(summary_obj.get("content"))
    else:
        summary = plain_text(summary_obj)

    skills = _skills(resume)
    stack: list[str] = []
    for skill in skills:
        for candidate in [skill["name"], *skill["keywords"]]:
            if candidate and candidate not in stack:
                stack.append(candidate)

    # Preserve the current GitHub selection settings during the migration. Project
    # selection can later move to GitHub pins/topics without requiring CV edits.
    project_rules = existing.get("projects")
    if not isinstance(project_rules, dict):
        project_rules = {
            "featured": [f"{username}/nemo"],
            "excluded": [f"{username}/{username}"],
            "auto_discovery": True,
            "max_projects": 6,
            "exclude_forks": True,
            "exclude_archived": True,
        }

    output: dict[str, Any] = {
        "schema_version": 2,
        "source": "Reactive Resume export (curated public projection)",
        "stack_window_days": int(existing.get("stack_window_days") or 730),
        "github_username": username,
        "display_name": plain_text(basics.get("name")) or username,
        "headline": plain_text(basics.get("headline")),
        "about": [summary] if summary else [],
        "links": _links(resume, username, existing.get("links")),
        "experience": _experience(resume),
        "education": _education(resume),
        "certifications": _certifications(resume),
        "skills": skills,
        "spoken_languages": _spoken_languages(resume),
        "resume_projects": _resume_projects(resume),
        "awards": _simple_items(resume, "awards", ("title", "awarder", "date", "description")),
        "publications": _simple_items(resume, "publications", ("title", "publisher", "date", "description")),
        "stack": stack,
        "projects": project_rules,
    }
    return output


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(rendered)
        temporary = Path(handle.name)
    temporary.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Reactive Resume JSON export (left untouched)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help=f"Output JSON (default: {DEFAULT_OUTPUT})")
    parser.add_argument("--github-username", default=None, help="Override the GitHub username")
    parser.add_argument("--check", action="store_true", help="Validate and report without writing the output")
    args = parser.parse_args(argv)

    source = args.input.expanduser().resolve()
    destination = args.output.expanduser().resolve()
    if not source.is_file():
        parser.error(f"input file does not exist: {source}")
    if source == destination:
        parser.error("input and output must be different files; the original export is never overwritten")

    try:
        resume = json.loads(source.read_text(encoding="utf-8"))
        existing = json.loads(destination.read_text(encoding="utf-8")) if destination.exists() else {}
        profile = extract_public_profile(resume, existing, args.github_username)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"import_reactive_resume: {error}", file=sys.stderr)
        return 1

    counts = {
        "experience": len(profile["experience"]),
        "education": len(profile["education"]),
        "certifications": len(profile["certifications"]),
        "skills": len(profile["skills"]),
        "spoken_languages": len(profile["spoken_languages"]),
        "resume_projects": len(profile["resume_projects"]),
    }
    print(json.dumps({"output": str(destination), "github_username": profile["github_username"], "extracted": counts,
                      "privacy": "phone, exact location, photo, metadata, references and hidden items excluded; header e-mail is included as a public contact link",
                      "written": not args.check}, ensure_ascii=False, indent=2))
    if not args.check:
        _atomic_write_json(destination, profile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
