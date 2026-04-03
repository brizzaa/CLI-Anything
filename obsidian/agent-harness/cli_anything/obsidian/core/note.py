"""note.py — CRUD su note Obsidian (.md con frontmatter YAML)."""

import datetime
import os
import re
import subprocess
import tempfile
from pathlib import Path

import frontmatter

from cli_anything.obsidian.core.vault import get_vault_path, VAULT_FOLDERS


# ── Slug ──────────────────────────────────────────────────────────────────────

def slug(title: str) -> str:
    """Converte un titolo in filename sicuro (max 80 car.)."""
    s = title.lower()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^\w-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:80]


# ── Risoluzione nota ───────────────────────────────────────────────────────────

def resolve_note(query: str) -> Path:
    """Risolve una nota per titolo (frontmatter) o filename.

    Regole:
    1. Cerca frontmatter title (case-insensitive)
    2. Cerca filename senza .md (case-insensitive)
    3. Match multipli → usa il primo per path alfabetico, stampa warning
    4. Nessun match → RuntimeError
    """
    vault = get_vault_path()
    query_lower = query.strip().lower()

    matches: list[Path] = []

    for md in vault.rglob("*.md"):
        try:
            post = frontmatter.load(str(md))
            fm_title = str(post.get("title", "")).strip().lower()
            if fm_title == query_lower:
                matches.append(md)
                continue
        except Exception:
            pass
        if md.stem.lower() == query_lower:
            if md not in matches:
                matches.append(md)

    if not matches:
        raise RuntimeError(f"Nota non trovata: {query}")

    matches.sort(key=lambda p: str(p))

    if len(matches) > 1:
        import click
        click.echo(
            f"  ⚠ Match multipli trovati, uso il primo:\n"
            + "\n".join(f"    • {m}" for m in matches)
        )

    return matches[0]


# ── Cartella target ────────────────────────────────────────────────────────────

def resolve_folder(folder_hint: str | None) -> Path:
    """Risolve un nome cartella (parziale o esatto) nel vault."""
    vault = get_vault_path()
    if not folder_hint:
        return vault / "1 - Rough Notes"

    hint_lower = folder_hint.strip().lower()
    for f in VAULT_FOLDERS:
        if hint_lower in f.lower():
            return vault / f
    # fallback: usa come path diretto
    return vault / folder_hint


# ── Create ────────────────────────────────────────────────────────────────────

def create_note(
    title: str,
    body: str | None = None,
    tags: list[str] | None = None,
    folder: str | None = None,
) -> Path:
    """Crea una nuova nota. Apre $EDITOR se body è None."""
    target_dir = resolve_folder(folder)
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = slug(title) + ".md"
    note_path = target_dir / filename

    if note_path.exists():
        raise RuntimeError(
            f"Nota già esistente: {note_path}. Usa 'note open' per modificarla."
        )

    fm_tags = tags or []
    today = datetime.date.today().isoformat()

    post = frontmatter.Post(
        body or "",
        title=title,
        tags=fm_tags,
        created=today,
        source="",
    )

    note_path.write_text(frontmatter.dumps(post), encoding="utf-8")

    if body is None:
        _open_in_editor(note_path)

    return note_path


# ── Open ──────────────────────────────────────────────────────────────────────

def open_note(query: str) -> Path:
    """Apre una nota in $EDITOR."""
    note_path = resolve_note(query)
    _open_in_editor(note_path)
    return note_path


def _open_in_editor(path: Path) -> None:
    editor = os.environ.get("EDITOR", "vim")
    subprocess.call([editor, str(path)])


# ── Show ──────────────────────────────────────────────────────────────────────

def show_note(query: str) -> str:
    """Restituisce il contenuto grezzo di una nota."""
    note_path = resolve_note(query)
    return note_path.read_text(encoding="utf-8")


# ── Move ──────────────────────────────────────────────────────────────────────

def move_note(query: str, to_folder: str) -> Path:
    """Sposta una nota in una nuova cartella."""
    note_path = resolve_note(query)
    target_dir = resolve_folder(to_folder)
    target_dir.mkdir(parents=True, exist_ok=True)

    new_path = target_dir / note_path.name
    if new_path.exists() and new_path != note_path:
        raise RuntimeError(f"File già esistente in destinazione: {new_path}")

    note_path.rename(new_path)
    return new_path


# ── Delete ────────────────────────────────────────────────────────────────────

def delete_note(query: str, confirm: bool = True) -> Path:
    """Elimina una nota (con conferma interattiva se confirm=True)."""
    import click
    note_path = resolve_note(query)

    if confirm:
        click.echo(f"  Eliminare '{note_path}'? [y/N] ", nl=False)
        ans = input().strip().lower()
        if ans != "y":
            raise RuntimeError("Eliminazione annullata.")

    note_path.unlink()
    return note_path


# ── List ──────────────────────────────────────────────────────────────────────

def list_notes(folder: str | None = None, tag: str | None = None) -> list[dict]:
    """Elenca note con metadati. Ordinato per data creazione decrescente."""
    vault = get_vault_path()

    if folder:
        search_root = resolve_folder(folder)
        mds = list(search_root.rglob("*.md"))
    else:
        mds = list(vault.rglob("*.md"))

    results = []
    for md in mds:
        try:
            post = frontmatter.load(str(md))
        except Exception:
            continue

        fm_tags = post.get("tags", [])
        if isinstance(fm_tags, str):
            fm_tags = [fm_tags]

        if tag:
            tag_lower = tag.lstrip("#").lower()
            tags_lower = [t.lstrip("#").lower() for t in fm_tags]
            if tag_lower not in tags_lower:
                continue

        try:
            rel = md.relative_to(vault)
            note_folder = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        except ValueError:
            note_folder = "(root)"

        results.append({
            "title": post.get("title", md.stem),
            "folder": note_folder,
            "tags": fm_tags,
            "created": str(post.get("created", "")),
            "path": str(md),
        })

    results.sort(key=lambda x: x["created"], reverse=True)
    return results


# ── Rename + wikilink update ───────────────────────────────────────────────────

def rename_note_and_update_links(
    note_path: Path, new_title: str, new_folder_path: Path
) -> Path:
    """Rinomina file e aggiorna tutti i wikilink nel vault."""
    vault = get_vault_path()
    old_stem = note_path.stem

    new_stem = slug(new_title)
    new_path = new_folder_path / (new_stem + ".md")

    # Aggiorna wikilink in tutto il vault
    pattern = re.compile(
        r"\[\[" + re.escape(old_stem) + r"(\|[^\]]+)?\]\]"
    )

    for md in vault.rglob("*.md"):
        if md == note_path:
            continue
        content = md.read_text(encoding="utf-8", errors="ignore")
        if old_stem in content:
            def replace_link(m):
                alias = m.group(1) or ""
                return f"[[{new_stem}{alias}]]"
            new_content = pattern.sub(replace_link, content)
            if new_content != content:
                md.write_text(new_content, encoding="utf-8")

    # Sposta il file
    new_folder_path.mkdir(parents=True, exist_ok=True)
    note_path.rename(new_path)
    return new_path
