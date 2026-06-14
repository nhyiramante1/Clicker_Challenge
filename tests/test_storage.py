import json
from pathlib import Path

from clicker_challenge.storage import LeaderboardStore, Settings, SettingsStore


def test_legacy_leaderboard_is_imported_and_migrated(tmp_path: Path) -> None:
    legacy = tmp_path / "legacy.json"
    current = tmp_path / "data" / "leaderboard.json"
    legacy.write_text(
        json.dumps(
            {
                "Nhyira": {
                    "easy": 10,
                    "medium": 0,
                    "hard": 0,
                    "X": 0,
                }
            }
        ),
        encoding="utf-8",
    )

    store = LeaderboardStore(path=current, legacy_path=legacy)

    record = store.data["players"]["Nhyira"]["easy"]
    assert record["best_score"] == 10
    assert record["accuracy"] is None
    assert record["highest_combo"] is None
    assert current.exists()
    assert json.loads(current.read_text(encoding="utf-8"))["version"] == 2


def test_personal_best_and_combo_are_updated_independently(tmp_path: Path) -> None:
    store = LeaderboardStore(
        path=tmp_path / "leaderboard.json",
        legacy_path=tmp_path / "missing.json",
    )

    assert store.update("Player", "easy", 20, 0.5, 8, "2026-01-02T00:00:00+00:00")
    assert not store.update(
        "Player",
        "easy",
        19,
        1.0,
        12,
        "2026-01-03T00:00:00+00:00",
    )
    record = store.data["players"]["Player"]["easy"]
    assert record["best_score"] == 20
    assert record["accuracy"] == 0.5
    assert record["highest_combo"] == 12

    assert store.update("Player", "easy", 20, 0.75, 10)
    assert store.data["players"]["Player"]["easy"]["accuracy"] == 0.75


def test_rankings_use_score_accuracy_then_earliest_time(tmp_path: Path) -> None:
    store = LeaderboardStore(
        path=tmp_path / "leaderboard.json",
        legacy_path=tmp_path / "missing.json",
    )
    store.update("Second", "hard", 30, 0.8, 5, "2026-01-02T00:00:00+00:00")
    store.update("First", "hard", 30, 0.9, 5, "2026-01-03T00:00:00+00:00")
    store.update("Third", "hard", 30, 0.8, 5, "2026-01-04T00:00:00+00:00")

    assert [name for name, _ in store.rankings("hard")] == [
        "First",
        "Second",
        "Third",
    ]


def test_malformed_files_fall_back_to_defaults(tmp_path: Path) -> None:
    settings_path = tmp_path / "settings.json"
    leaderboard_path = tmp_path / "leaderboard.json"
    settings_path.write_text("{broken", encoding="utf-8")
    leaderboard_path.write_text("{broken", encoding="utf-8")

    settings = SettingsStore(settings_path).load()
    leaderboard = LeaderboardStore(
        leaderboard_path,
        legacy_path=tmp_path / "missing.json",
    )

    assert settings == Settings()
    assert leaderboard.data == {"version": 2, "players": {}}


def test_settings_are_validated_and_saved_atomically(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "music_volume": 4,
                "sfx_volume": -1,
                "last_player": "  Nhyira  ",
            }
        ),
        encoding="utf-8",
    )
    store = SettingsStore(path)
    settings = store.load()

    assert settings.music_volume == 1.0
    assert settings.sfx_volume == 0.0
    assert settings.last_player == "Nhyira"

    settings.fullscreen = True
    store.save(settings)
    assert not path.with_suffix(".json.tmp").exists()
    assert json.loads(path.read_text(encoding="utf-8"))["fullscreen"] is True
