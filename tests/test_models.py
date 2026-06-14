from clicker_challenge.config import DIFFICULTIES
from clicker_challenge.models import GameSession


class FakeClock:
    def __init__(self) -> None:
        self.value = 100.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


def test_difficulty_configuration_matches_game_design() -> None:
    assert DIFFICULTIES["easy"].target_count == 1
    assert DIFFICULTIES["easy"].movement_ms == 1400
    assert DIFFICULTIES["medium"].target_count == 2
    assert DIFFICULTIES["medium"].movement_ms == 1000
    assert DIFFICULTIES["hard"].target_count == 3
    assert DIFFICULTIES["hard"].movement_ms == 700
    assert DIFFICULTIES["X"].target_count == 2
    assert DIFFICULTIES["X"].movement_ms == 150
    assert {level.duration_seconds for level in DIFFICULTIES.values()} == {30}


def test_scoring_combo_multiplier_and_accuracy() -> None:
    session = GameSession(DIFFICULTIES["easy"])

    for _ in range(9):
        assert session.register_hit() == 1
    assert session.score == 9
    assert session.multiplier == 1

    assert session.register_hit() == 2
    assert session.score == 11
    assert session.multiplier == 2
    assert session.highest_combo == 10

    session.register_miss()
    assert session.combo == 0
    assert session.multiplier == 1
    assert session.accuracy == 10 / 11


def test_multiplier_caps_at_four() -> None:
    session = GameSession(DIFFICULTIES["X"])
    for _ in range(40):
        session.register_hit()
    assert session.multiplier == 4
    assert session.highest_combo == 40


def test_pause_excludes_paused_time_and_prevents_input() -> None:
    clock = FakeClock()
    session = GameSession(DIFFICULTIES["easy"], clock=clock)
    clock.advance(5)
    session.pause()
    assert session.remaining_seconds() == 25

    clock.advance(20)
    assert session.remaining_seconds() == 25
    assert session.register_hit() == 0
    session.register_miss()
    assert session.hits == 0
    assert session.misses == 0

    session.resume()
    clock.advance(3)
    assert session.remaining_seconds() == 22


def test_finished_session_is_stable() -> None:
    clock = FakeClock()
    session = GameSession(DIFFICULTIES["hard"], clock=clock)
    clock.advance(8)
    session.finish()
    remaining = session.remaining_seconds()
    clock.advance(10)
    assert session.remaining_seconds() == remaining
    assert session.register_hit() == 0
