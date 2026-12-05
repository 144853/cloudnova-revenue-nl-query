"""Load config/rules.yaml, with a few environment overrides. No rule lives in code."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    path = Path(os.environ.get("CLOUDNOVA_CONFIG", ROOT / "config" / "rules.yaml"))
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    cfg = yaml.safe_load(path.read_text())

    if fx := os.environ.get("CLOUDNOVA_FX_DIRECTION"):
        cfg["fx_direction"] = fx
    if model := os.environ.get("CLOUDNOVA_MODEL"):
        cfg["nl"]["model"] = model
    if cfg["fx_direction"] not in ("multiply", "divide"):
        raise ValueError(f"fx_direction must be multiply|divide, got {cfg['fx_direction']!r}")

    for key in ("raw_csv", "database"):
        p = Path(cfg["paths"][key])
        cfg["paths"][key] = p if p.is_absolute() else ROOT / p
    return cfg
