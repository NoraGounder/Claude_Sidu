"""Load config.yaml and merge the private profile.local.yaml on top."""
from __future__ import annotations

import copy
import datetime as dt
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load(config_path: str | None = None, profile_path: str | None = None) -> dict:
    cfg = yaml.safe_load((Path(config_path) if config_path else ROOT / "config.yaml").read_text())
    prof_file = Path(profile_path) if profile_path else Path(os.environ.get("FLATHUNT_PROFILE", ROOT / "profile.local.yaml"))
    profile = yaml.safe_load(prof_file.read_text()) if prof_file.exists() else {}
    cfg = _merge(cfg, profile or {})
    cfg["_has_profile"] = bool(profile)
    for key in ("earliest_move_in", "ideal_move_in_by", "latest_move_in"):
        v = cfg["search"].get(key)
        if isinstance(v, str):
            cfg["search"][key] = dt.date.fromisoformat(v)
    cfg["_data_dir"] = Path(os.environ.get("FLATHUNT_DATA", ROOT / "data"))
    cfg["_out_dir"] = Path(os.environ.get("FLATHUNT_OUT", ROOT / "out"))
    cfg["_data_dir"].mkdir(parents=True, exist_ok=True)
    cfg["_out_dir"].mkdir(parents=True, exist_ok=True)
    return cfg
