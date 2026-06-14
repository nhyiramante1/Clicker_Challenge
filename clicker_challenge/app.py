from __future__ import annotations

import tkinter as tk
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image, ImageTk

from .audio import AudioManager
from .config import (
    DESIGN_HEIGHT,
    DESIGN_WIDTH,
    MIN_HEIGHT,
    MIN_WIDTH,
    WINDOWED_HEIGHT,
    WINDOWED_WIDTH,
)
from .paths import asset_path
from .storage import LeaderboardStore, SettingsStore

if TYPE_CHECKING:
    from .screens import Screen


@dataclass(frozen=True)
class Viewport:
    width: int
    height: int
    scale: float
    offset_x: int
    offset_y: int

    @classmethod
    def calculate(cls, width: int, height: int) -> "Viewport":
        width = max(1, width)
        height = max(1, height)
        scale = min(width / DESIGN_WIDTH, height / DESIGN_HEIGHT)
        content_width = round(DESIGN_WIDTH * scale)
        content_height = round(DESIGN_HEIGHT * scale)
        return cls(
            width,
            height,
            scale,
            (width - content_width) // 2,
            (height - content_height) // 2,
        )

    def point(self, x: float, y: float) -> tuple[int, int]:
        return (
            round(self.offset_x + x * self.scale),
            round(self.offset_y + y * self.scale),
        )

    def rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
    ) -> tuple[int, int, int, int]:
        px, py = self.point(x, y)
        return (
            px,
            py,
            max(1, round(width * self.scale)),
            max(1, round(height * self.scale)),
        )

    def logical_point(self, x: float, y: float) -> tuple[float, float]:
        return (
            (x - self.offset_x) / self.scale,
            (y - self.offset_y) / self.scale,
        )


class ImageCache:
    _MAX_RENDERED = 50

    def __init__(self) -> None:
        self._source: dict[Path, Image.Image] = {}
        self._rendered: OrderedDict[tuple[Path, int, int], ImageTk.PhotoImage] = OrderedDict()

    def get(self, path: Path, width: int, height: int) -> ImageTk.PhotoImage:
        key = (path, max(1, width), max(1, height))
        if key in self._rendered:
            self._rendered.move_to_end(key)
            return self._rendered[key]
        source = self._source.setdefault(path, Image.open(path).convert("RGBA"))
        resized = source.resize((key[1], key[2]), Image.Resampling.LANCZOS)
        self._rendered[key] = ImageTk.PhotoImage(resized)
        if len(self._rendered) > self._MAX_RENDERED:
            self._rendered.popitem(last=False)
        return self._rendered[key]


class ClickerChallengeApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("The Clicker Challenge")
        self.root.geometry(f"{WINDOWED_WIDTH}x{WINDOWED_HEIGHT}")
        self.root.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.root.configure(bg="black")

        self.canvas = tk.Canvas(
            self.root,
            bg="black",
            highlightthickness=0,
            borderwidth=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.settings_store = SettingsStore()
        self.settings = self.settings_store.load()
        self.leaderboard = LeaderboardStore()
        self.audio = AudioManager(self.settings)
        self.images = ImageCache()
        self.viewport = Viewport.calculate(WINDOWED_WIDTH, WINDOWED_HEIGHT)
        self.current_screen: Screen | None = None
        self._resize_after: str | None = None

        self.root.attributes("-fullscreen", self.settings.fullscreen)
        self.root.bind("<Configure>", self._queue_resize)
        self.root.bind("<Escape>", self._handle_escape)
        self.root.bind("<Key-r>", self._handle_restart)
        self.root.bind("<Key-R>", self._handle_restart)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def run(self) -> None:
        from .screens import MainMenuScreen

        self.show(MainMenuScreen)
        self.root.mainloop()

    def show(self, screen_type: type[Screen], **kwargs: object) -> None:
        if self.current_screen is not None:
            self.current_screen.cleanup()
        self.canvas.delete("all")
        self.current_screen = screen_type(self, **kwargs)
        self.current_screen.build()
        self.current_screen.resize(self.viewport)

    def image(
        self,
        category: str,
        filename: str,
        width: int,
        height: int,
    ) -> ImageTk.PhotoImage:
        return self.images.get(asset_path(category, filename), width, height)

    def set_fullscreen(self, enabled: bool) -> None:
        self.settings.fullscreen = enabled
        self.root.attributes("-fullscreen", enabled)
        self.settings_store.save(self.settings)

    def save_settings(self) -> None:
        self.settings_store.save(self.settings)
        self.audio.apply_settings()

    def close(self) -> None:
        if self.current_screen is not None:
            self.current_screen.cleanup()
        self.save_settings()
        self.audio.shutdown()
        self.root.destroy()

    def _queue_resize(self, event: tk.Event[tk.Misc]) -> None:
        if event.widget is not self.root:
            return
        if self._resize_after is not None:
            self.root.after_cancel(self._resize_after)
        self._resize_after = self.root.after(80, self._apply_resize)

    def _apply_resize(self) -> None:
        self._resize_after = None
        self.viewport = Viewport.calculate(
            self.root.winfo_width(),
            self.root.winfo_height(),
        )
        if self.current_screen is not None:
            self.current_screen.resize(self.viewport)

    def _handle_escape(self, _event: tk.Event[tk.Misc]) -> None:
        if self.current_screen is not None:
            self.current_screen.on_escape()

    def _handle_restart(self, _event: tk.Event[tk.Misc]) -> None:
        if self.current_screen is not None:
            self.current_screen.on_restart()
