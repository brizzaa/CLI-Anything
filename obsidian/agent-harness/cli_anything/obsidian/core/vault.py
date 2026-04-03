"""vault.py — Gestione config vault Obsidian.

Config in ~/.cli-anything-obsidian/config.json:
  vault_path: path al vault
  google_api_key: chiave Gemini API (opzionale, fallback su env GOOGLE_API_KEY)
"""

import json
import os
from pathlib import Path

_CONFIG_DIR = Path.home() / ".cli-anything-obsidian"
_CONFIG_FILE = _CONFIG_DIR / "config.json"

VAULT_FOLDERS = [
    "1 - Rough Notes",
    "2 - Source Material",
    "3 - Tags",
    "4 - Indexes",
    "5 - Templates",
    "6 - Main Notes",
]


def _load_config() -> dict:
    if _CONFIG_FILE.exists():
        return json.loads(_CONFIG_FILE.read_text())
    return {}


def _save_config(cfg: dict) -> None:
    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))


def get_vault_path() -> Path:
    """Restituisce il path del vault. Errore se non configurato o non esistente."""
    cfg = _load_config()
    raw = cfg.get("vault_path")
    if not raw:
        raise RuntimeError("Vault non configurato. Usa: vault set <path>")
    p = Path(raw)
    if not p.exists():
        raise RuntimeError(f"Vault non trovato in {p}.")
    return p


def set_vault_path(path: str) -> None:
    cfg = _load_config()
    cfg["vault_path"] = str(Path(path).expanduser().resolve())
    _save_config(cfg)


def get_api_key() -> str:
    """Lookup API key: env var → config file → errore."""
    key = os.environ.get("GOOGLE_API_KEY")
    if key:
        return key
    cfg = _load_config()
    key = cfg.get("google_api_key")
    if key:
        return key
    raise RuntimeError(
        "API key non configurata. Imposta GOOGLE_API_KEY o usa: vault set-key <key>"
    )


def set_api_key(key: str) -> None:
    cfg = _load_config()
    cfg["google_api_key"] = key
    _save_config(cfg)


def vault_status() -> dict:
    """Ritorna info sullo stato del vault."""
    cfg = _load_config()
    raw_path = cfg.get("vault_path", "")
    has_key = bool(os.environ.get("GOOGLE_API_KEY") or cfg.get("google_api_key"))

    total_notes = 0
    if raw_path and Path(raw_path).exists():
        total_notes = len(list(Path(raw_path).rglob("*.md")))

    return {
        "vault_path": raw_path or "(non configurato)",
        "total_notes": total_notes,
        "api_key_configured": has_key,
    }


def vault_stats() -> dict:
    """Note per cartella + top 10 tag per frequenza."""
    import re
    vault = get_vault_path()

    notes_per_folder: dict[str, int] = {}
    tag_counts: dict[str, int] = {}

    for md in vault.rglob("*.md"):
        # Cartella relativa (primo livello)
        try:
            rel = md.relative_to(vault)
            folder = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        except ValueError:
            folder = "(root)"
        notes_per_folder[folder] = notes_per_folder.get(folder, 0) + 1

        # Tag
        content = md.read_text(errors="ignore")
        # Frontmatter tags
        fm_match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if fm_match:
            fm_block = fm_match.group(1)
            tags_match = re.search(r"^tags:\s*\[([^\]]*)\]", fm_block, re.MULTILINE)
            if tags_match:
                for t in tags_match.group(1).split(","):
                    t = t.strip().strip('"').strip("'")
                    if t:
                        tag_counts[t] = tag_counts.get(t, 0) + 1
        # Body tags: #parola o #parola/sottocategoria, non seguito da (
        body_tags = re.findall(r"(?:^|(?<=\s))(#[\w/]+)(?!\()", content)
        for t in body_tags:
            tag_counts[t] = tag_counts.get(t, 0) + 1

    top_tags = sorted(tag_counts.items(), key=lambda x: -x[1])[:10]
    return {
        "notes_per_folder": notes_per_folder,
        "top_tags": top_tags,
    }


def get_top_tags(n: int = 50) -> list[str]:
    """Ritorna i top N tag del vault per frequenza."""
    import re
    vault = get_vault_path()
    tag_counts: dict[str, int] = {}

    for md in vault.rglob("*.md"):
        content = md.read_text(errors="ignore")
        fm_match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if fm_match:
            fm_block = fm_match.group(1)
            tags_match = re.search(r"^tags:\s*\[([^\]]*)\]", fm_block, re.MULTILINE)
            if tags_match:
                for t in tags_match.group(1).split(","):
                    t = t.strip().strip('"').strip("'")
                    if t:
                        tag_counts[t] = tag_counts.get(t, 0) + 1
        body_tags = re.findall(r"(?:^|(?<=\s))(#[\w/]+)(?!\()", content)
        for t in body_tags:
            tag_counts[t] = tag_counts.get(t, 0) + 1

    return [t for t, _ in sorted(tag_counts.items(), key=lambda x: -x[1])[:n]]
