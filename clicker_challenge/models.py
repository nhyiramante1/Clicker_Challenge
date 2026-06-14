from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Callable

from .config import DifficultyConfig

Clock = Callable[[], float]


@dataclass
class GameSession:
    difficulty: DifficultyConfig
    clock: Clock = time.monotonic
    score: int = 0
    hits: int = 0
    misses: int = 0
    combo: int = 0
    highest_combo: int = 0
    status: str = "active"
    _started_at: float = field(init=False)
    _paused_at: float | None = field(default=None, init=False)
    _paused_total: float = field(default=0.0, init=False)
    _finished_at: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._started_at = self.clock()

    @property
    def accuracy(self) -> float:
        attempts = self.hits + self.misses
        return self.hits / attempts if attempts else 0.0

    @property
    def multiplier(self) -> int:
        return 1 + min(self.combo // 10, 3)

    def elapsed(self, now: float | None = None) -> float:
        current = self.clock() if now is None else now
        if self.status == "paused" and self._paused_at is not None:
            current = self._paused_at
        elif self.status == "finished" and self._finished_at is not None:
            current = self._finished_at
        return max(0.0, current - self._started_at - self._paused_total)

    def remaining(self, now: float | None = None) -> float:
        return max(0.0, self.difficulty.duration_seconds - self.elapsed(now))

    def remaining_seconds(self, now: float | None = None) -> int:
        return math.ceil(self.remaining(now))

    def register_hit(self) -> int:
        if self.status != "active":
            return 0
        self.hits += 1
        self.combo += 1
        self.highest_combo = max(self.highest_combo, self.combo)
        points = self.multiplier
        self.score += points
        return points

    def register_miss(self) -> None:
        if self.status != "active":
            return
        self.misses += 1
        self.combo = 0

    def pause(self) -> None:
        if self.status != "active":
            return
        self.status = "paused"
        self._paused_at = self.clock()

    def resume(self) -> None:
        if self.status != "paused" or self._paused_at is None:
            return
        self._paused_total += self.clock() - self._paused_at
        self._paused_at = None
        self.status = "active"

    def finish(self) -> None:
        if self.status == "finished":
            return
        if self.status == "paused" and self._paused_at is not None:
            self._paused_total += self.clock() - self._paused_at
            self._paused_at = None
        self._finished_at = self.clock()
        self.status = "finished"

    def statistics(self) -> dict[str, int | float | str]:
        return {
            "level": self.difficulty.key,
            "score": self.score,
            "hits": self.hits,
            "misses": self.misses,
            "accuracy": self.accuracy,
            "highest_combo": self.highest_combo,
        }
