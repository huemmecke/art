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


def expand_path(value: str | Path) -> Path:
    return Path(os.path.expanduser(str(value))).resolve()


def load_pipeline_config(config_path: Path | None = None) -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML fehlt. pip install pyyaml")
    path = config_path or DEFAULT_CONFIG
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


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
