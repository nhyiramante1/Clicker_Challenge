from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DIFFICULTIES
from .paths import legacy_leaderboard_path, user_data_dir


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default
    return value if isinstance(value, dict) else default


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    os.replace(temporary, path)


@dataclass
class Settings:
    music_volume: float = 0.6
    sfx_volume: float = 0.8
    music_muted: bool = False
    sfx_muted: bool = False
    fullscreen: bool = False
    last_player: str = "Guest"


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or user_data_dir() / "settings.json"

    def load(self) -> Settings:
        raw = _read_json(self.path, {})
        return Settings(
            music_volume=_volume(raw.get("music_volume"), 0.6),
            sfx_volume=_volume(raw.get("sfx_volume"), 0.8),
            music_muted=bool(raw.get("music_muted", False)),
            sfx_muted=bool(raw.get("sfx_muted", False)),
            fullscreen=bool(raw.get("fullscreen", False)),
            last_player=_player_name(raw.get("last_player")),
        )

    def save(self, settings: Settings) -> None:
        _atomic_write(self.path, {"version": 1, **asdict(settings)})


class LeaderboardStore:
    def __init__(
        self,
        path: Path | None = None,
        legacy_path: Path | None = None,
    ) -> None:
        self.path = path or user_data_dir() / "leaderboard.json"
        self.legacy_path = legacy_path or legacy_leaderboard_path()
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists() and self.legacy_path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.legacy_path, self.path)
        raw = _read_json(self.path, {"version": 2, "players": {}})
        migrated = self._migrate(raw)
        if migrated != raw:
            _atomic_write(self.path, migrated)
        return migrated

    @staticmethod
    def _migrate(raw: dict[str, Any]) -> dict[str, Any]:
        source = raw.get("players") if isinstance(raw.get("players"), dict) else raw
        players: dict[str, Any] = {}
        for name, levels in source.items():
            if name in {"version", "players"} or not isinstance(levels, dict):
                continue
            normalized_levels: dict[str, Any] = {}
            for level in DIFFICULTIES:
                value = levels.get(level, 0)
                if isinstance(value, (int, float)):
                    normalized_levels[level] = {
                        "best_score": max(0, int(value)),
                        "accuracy": None,
                        "highest_combo": None,
                        "achieved_at": None,
                    }
                elif isinstance(value, dict):
                    normalized_levels[level] = {
                        "best_score": max(0, _int(value.get("best_score"))),
                        "accuracy": _optional_accuracy(value.get("accuracy")),
                        "highest_combo": _optional_int(value.get("highest_combo")),
                        "achieved_at": value.get("achieved_at")
                        if isinstance(value.get("achieved_at"), str)
                        else None,
                    }
                else:
                    normalized_levels[level] = _empty_record()
            players[str(name)] = normalized_levels
        return {"version": 2, "players": players}

    def ensure_player(self, name: str) -> None:
        players = self.data["players"]
        if name not in players:
            players[name] = {level: _empty_record() for level in DIFFICULTIES}
            self.save()

    def update(
        self,
        player: str,
        level: str,
        score: int,
        accuracy: float,
        highest_combo: int,
        achieved_at: str | None = None,
    ) -> bool:
        self.ensure_player(player)
        record = self.data["players"][player][level]
        old_score = record["best_score"]
        old_accuracy = record["accuracy"]
        is_personal_best = score > old_score or (
            score == old_score
            and (old_accuracy is None or accuracy > old_accuracy)
        )
        if is_personal_best:
            record.update(
                {
                    "best_score": score,
                    "accuracy": accuracy,
                    "achieved_at": achieved_at or _timestamp(),
                }
            )
        previous_combo = record["highest_combo"] or 0
        record["highest_combo"] = max(previous_combo, highest_combo)
        self.save()
        return is_personal_best

    def rankings(self, level: str) -> list[tuple[str, dict[str, Any]]]:
        rows = [
            (name, levels[level])
            for name, levels in self.data["players"].items()
            if levels[level]["best_score"] > 0
        ]
        return sorted(
            rows,
            key=lambda row: (
                -row[1]["best_score"],
                -(row[1]["accuracy"] if row[1]["accuracy"] is not None else -1),
                row[1]["achieved_at"] or "9999-12-31T23:59:59+00:00",
                row[0].lower(),
            ),
        )

    def save(self) -> None:
        _atomic_write(self.path, self.data)


def _empty_record() -> dict[str, Any]:
    return {
        "best_score": 0,
        "accuracy": None,
        "highest_combo": None,
        "achieved_at": None,
    }


def _volume(value: Any, default: float) -> float:
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return default


def _player_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return "Guest"
    return value.strip()[:32]


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _optional_int(value: Any) -> int | None:
    return None if value is None else max(0, _int(value))


def _optional_accuracy(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return None


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
