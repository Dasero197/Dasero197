#!/usr/bin/env python3
"""CV document catalogue validation and README rendering."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

PLACEHOLDER_RE = re.compile(r"\{\{cv:([a-z0-9][a-z0-9_-]{0,63})\}\}")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class CatalogError(ValueError):
    pass


def load_catalog(path: Path, root: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "intro_paragraph": "", "documents": []}
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CatalogError(f"Invalid CV catalogue JSON: {error}") from error
    if not isinstance(catalog, dict) or not isinstance(catalog.get("documents", []), list):
        raise CatalogError("CV catalogue must be an object containing a 'documents' array")
    paragraph = catalog.get("intro_paragraph", "")
    if not isinstance(paragraph, str):
        raise CatalogError("'intro_paragraph' must be a string")
    if "\n" in paragraph.strip():
        raise CatalogError("'intro_paragraph' must be one compact paragraph (no line breaks)")

    docs = catalog.get("documents", [])
    ids: set[str] = set()
    checked = []
    for index, item in enumerate(docs, 1):
        if not isinstance(item, dict):
            raise CatalogError(f"Document #{index} must be an object")
        doc_id = str(item.get("id", ""))
        if not ID_RE.fullmatch(doc_id):
            raise CatalogError(f"Invalid document id at entry #{index}: {doc_id!r}")
        if doc_id in ids:
            raise CatalogError(f"Duplicate CV document id: {doc_id}")
        ids.add(doc_id)
        title = str(item.get("title", "")).strip()
        label = str(item.get("link_label", "")).strip()
        description = str(item.get("description", "")).strip()
        relative = str(item.get("file", "")).strip()
        if not title or not label or not relative:
            raise CatalogError(f"Document '{doc_id}' needs title, link_label and file")
        file_path = Path(relative)
        if file_path.is_absolute() or ".." in file_path.parts:
            raise CatalogError(f"Unsafe path for CV '{doc_id}': {relative}")
        if file_path.suffix.lower() != ".pdf":
            raise CatalogError(f"CV '{doc_id}' must reference a .pdf file")
        if not file_path.as_posix().startswith("assets/cv/"):
            raise CatalogError(f"CV '{doc_id}' must be stored under assets/cv/")
        resolved_root = (root / file_path).resolve()
        allowed_root = (root / "assets" / "cv").resolve()
        if allowed_root not in resolved_root.parents:
            raise CatalogError(f"CV path escapes assets/cv: {relative}")
        if not resolved_root.is_file():
            raise CatalogError(f"CV PDF does not exist: {relative}")
        try:
            order = int(item.get("order", index))
        except (TypeError, ValueError):
            order = index
        checked.append({
            "id": doc_id, "title": title, "link_label": label,
            "description": description, "file": file_path.as_posix(), "order": order,
        })

    known = {item["id"] for item in checked}
    referenced = set(PLACEHOLDER_RE.findall(paragraph))
    missing = sorted(referenced - known)
    if missing:
        raise CatalogError("Unknown CV placeholder(s): " + ", ".join(f"{{{{cv:{key}}}}}" for key in missing))
    catalog["documents"] = sorted(checked, key=lambda item: (item["order"], item["title"].lower()))
    return catalog


def render_intro(catalog: dict[str, Any]) -> str:
    paragraph = str(catalog.get("intro_paragraph") or "").strip()
    by_id = {item["id"]: item for item in catalog.get("documents", [])}

    def replace(match: re.Match[str]) -> str:
        item = by_id[match.group(1)]
        href = quote(item["file"], safe="/.-_")
        label = item["link_label"].replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f'[{label}](./{href})'

    rendered = PLACEHOLDER_RE.sub(replace, paragraph)
    # Unknown brace syntax is probably a typo; do not silently publish it.
    if "{{cv:" in rendered:
        raise CatalogError("Malformed CV placeholder in intro_paragraph")
    return rendered


def render_table(catalog: dict[str, Any]) -> str:
    documents = catalog.get("documents", [])
    if not documents:
        return ""
    rows = [
        "| Document | Présentation | Téléchargement |",
        "|---|---|---|",
    ]
    for item in documents:
        href = "./" + quote(item["file"], safe="/.-_")
        description = item["description"].replace("|", "\\|").replace("\n", " ")
        title = item["title"].replace("|", "\\|")
        rows.append(f"| **{title}** | {description} | [Télécharger le PDF]({href}) |")
    return "\n".join(rows)
