"""Gemeinsame Pfad-/Config-Helfer für die Katalog-Pipeline."""

from __future__ import annotations

import os
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

CATALOG_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = CATALOG_ROOT / "config" / "pipeline.yaml"
ARCHIVES_DIR = CATALOG_ROOT / "config" / "archives"


def expand_path(value: str | Path) -> Path:
    return Path(os.path.expanduser(str(value))).resolve()


def load_pipeline_config(config_path: Path | None = None) -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML fehlt. pip install pyyaml")
    path = config_path or DEFAULT_CONFIG
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


def archive_profile_path(config: dict | None = None) -> Path | None:
    """Resolve archive profile YAML relative to catalog/config/."""
    cfg = config if config is not None else load_pipeline_config()
    rel = cfg.get("archive_profile")
    if not rel:
        return None
    path = Path(str(rel))
    if not path.is_absolute():
        path = CATALOG_ROOT / "config" / path
    return path


def load_archive_profile(config: dict | None = None) -> dict | None:
    """Load archive constants (AAT pool + local work groups). Returns None if unset."""
    if yaml is None:
        raise RuntimeError("PyYAML fehlt. pip install pyyaml")
    path = archive_profile_path(config)
    if path is None:
        return None
    if not path.is_file():
        raise FileNotFoundError(f"archive_profile fehlt: {path}")
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def resolve_vocab_term(profile: dict, field: str, raw: str) -> dict | None:
    """Map freestyle / alias text onto a controlled term from the archive profile.

    field: object_types | materials | techniques | work_groups
    Returns the matching term dict or None.
    """
    if not profile or not raw:
        return None
    needle = str(raw).strip().lower()
    if not needle:
        return None
    terms = profile.get(field) or []
    for term in terms:
        candidates = [
            str(term.get("id") or ""),
            str(term.get("label") or ""),
            str(term.get("label_de") or ""),
            str(term.get("label_en") or ""),
            str(term.get("slug") or ""),
            *[str(a) for a in (term.get("aliases") or [])],
        ]
        if any(c.strip().lower() == needle for c in candidates if c):
            return term
    return None


def data_root(config: dict | None = None) -> Path:
    env = os.environ.get("CATALOG_DATA_ROOT")
    if env:
        return expand_path(env)
    cfg = config if config is not None else load_pipeline_config()
    return expand_path(cfg.get("data_root", "~/CatalogData"))


def ensure_layout(root: Path) -> dict[str, Path]:
    paths = {
        "root": root,
        "inbox": root / "inbox",
        "work": root / "work",
        "masters": root / "masters",
        "sidecars": root / "sidecars",
        "quarantine": root / "quarantine",
        "manifests": root / "manifests",
        "reports": root / "reports",
        "derivatives": root / "derivatives",
        "highres": root / "derivatives" / "highres",
        "web": root / "derivatives" / "web",
        "thumb": root / "derivatives" / "thumb",
        "proxy": root / "derivatives" / "proxy",
        "poster": root / "derivatives" / "poster",
        "keyframes": root / "derivatives" / "keyframes",
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths
