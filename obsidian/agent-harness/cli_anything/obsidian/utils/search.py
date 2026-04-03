"""search.py — Ricerca full-text, tag e backlink nel vault Obsidian."""

import re
from pathlib import Path

import frontmatter

from cli_anything.obsidian.core.vault import get_vault_path


def search_text(query: str) -> list[dict]:
    """Full-text search (case-insensitive) su tutti i .md del vault.

    Returns lista di {path, line_number, line}.
    """
    vault = get_vault_path()
    results = []
    query_lower = query.lower()

    for md in vault.rglob("*.md"):
        try:
            lines = md.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            if query_lower in line.lower():
                results.append({
                    "path": str(md.relative_to(vault)),
                    "line_number": i,
                    "line": line.strip(),
                })

    return results


def search_tag(tag: str) -> list[dict]:
    """Cerca note che contengono il tag (frontmatter o body).

    Returns lista di {path, title}.
    """
    vault = get_vault_path()
    tag_lower = tag.lstrip("#").lower()
    results = []

    for md in vault.rglob("*.md"):
        try:
            post = frontmatter.load(str(md))
        except Exception:
            continue

        # Controlla frontmatter
        fm_tags = post.get("tags", [])
        if isinstance(fm_tags, str):
            fm_tags = [fm_tags]
        fm_tags_lower = [t.lstrip("#").lower() for t in fm_tags]
        if tag_lower in fm_tags_lower:
            results.append({
                "path": str(md.relative_to(vault)),
                "title": post.get("title", md.stem),
            })
            continue

        # Controlla body: #parola o #parola/sottocategoria, non seguito da (
        body_tags = re.findall(r"(?:^|(?<=\s))(#[\w/]+)(?!\()", post.content)
        body_tags_lower = [t.lstrip("#").lower() for t in body_tags]
        if tag_lower in body_tags_lower:
            results.append({
                "path": str(md.relative_to(vault)),
                "title": post.get("title", md.stem),
            })

    return results


def search_links(query: str) -> list[dict]:
    """Cerca note che contengono wikilink alla nota cercata.

    Cerca sia per filename (stem) sia per frontmatter title.
    Returns lista di {path, line_number, line}.
    """
    vault = get_vault_path()

    # Trova la nota target per ottenere stem e title
    try:
        from cli_anything.obsidian.core.note import resolve_note
        target = resolve_note(query)
        target_stem = target.stem
        try:
            post = frontmatter.load(str(target))
            target_title = str(post.get("title", target_stem))
        except Exception:
            target_title = target_stem
    except RuntimeError:
        # Se non trova la nota, cerca direttamente per query
        target_stem = query
        target_title = query

    patterns = [
        re.compile(r"\[\[" + re.escape(target_stem) + r"(?:\|[^\]]+)?\]\]"),
    ]
    if target_title != target_stem:
        patterns.append(
            re.compile(r"\[\[" + re.escape(target_title) + r"(?:\|[^\]]+)?\]\]")
        )

    results = []
    for md in vault.rglob("*.md"):
        try:
            lines = md.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            if any(p.search(line) for p in patterns):
                results.append({
                    "path": str(md.relative_to(vault)),
                    "line_number": i,
                    "line": line.strip(),
                })

    return results
