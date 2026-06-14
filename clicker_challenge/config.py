from dataclasses import dataclass

DESIGN_WIDTH = 1920
DESIGN_HEIGHT = 1080
WINDOWED_WIDTH = 1280
WINDOWED_HEIGHT = 720
MIN_WIDTH = 960
MIN_HEIGHT = 540

PLAYFIELD = (150, 250, 1600, 900)

TARGET_WIDTH = 49
TARGET_HEIGHT = 75


@dataclass(frozen=True)
class DifficultyConfig:
    key: str
    label: str
    target_count: int
    movement_ms: int
    duration_seconds: int = 30


DIFFICULTIES = {
    "easy": DifficultyConfig("easy", "Level 1: Easy", 1, 1400),
    "medium": DifficultyConfig("medium", "Level 2: Medium", 2, 1000),
    "hard": DifficultyConfig("hard", "Level 3: Hard", 3, 700),
    "X": DifficultyConfig("X", "Level X: Impossible", 2, 150),
}

BACKGROUND_TRACKS = (
    "loading_music.mp3",
    "music 1.mp3",
    "Music 2.mp3",
)
IMPOSSIBLE_TRACK = "Impossible Level Track.mp3"

COLORS = {
    "black": "#07090d",
    "panel": "#11151c",
    "panel_alt": "#191f29",
    "white": "#f7f8fa",
    "muted": "#b6bdc9",
    "green": "#2e9d58",
    "blue": "#2474c7",
    "red": "#c83e45",
    "gold": "#efb83f",
}
