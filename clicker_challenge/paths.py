from __future__ import annotations

import os
import sys
from pathlib import Path


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def bundle_root() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    return Path(frozen_root) if frozen_root else project_root()


def asset_path(category: str, filename: str) -> Path:
    return bundle_root() / "assets" / category / filename


def user_data_dir() -> Path:
    local_app_data = os.getenv("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    target = base / "ManteGames" / "ClickerChallenge"
    target.mkdir(parents=True, exist_ok=True)
    return target


def legacy_leaderboard_path() -> Path:
    project_copy = project_root() / "leaderboard.json"
    if project_copy.exists():
        return project_copy
    return asset_path("data", "legacy_leaderboard.json")
