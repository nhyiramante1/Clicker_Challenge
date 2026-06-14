from __future__ import annotations

import random
import tkinter as tk
import unicodedata
from dataclasses import dataclass
from tkinter import simpledialog
from typing import TYPE_CHECKING, Callable

from .config import (
    COLORS,
    DESIGN_HEIGHT,
    DESIGN_WIDTH,
    DIFFICULTIES,
    PLAYFIELD,
    TARGET_HEIGHT,
    TARGET_WIDTH,
)
from .models import GameSession

if TYPE_CHECKING:
    from .app import ClickerChallengeApp, Viewport


@dataclass
class WidgetPlacement:
    widget: tk.Widget
    x: int
    y: int
    width: int
    height: int
    font_size: int | None = None


@dataclass
class TextPlacement:
    item_id: int
    x: int
    y: int
    font_size: int
    weight: str = "normal"


class Screen:
    background_filename: str | None = None

    def __init__(self, app: ClickerChallengeApp, **_: object) -> None:
        self.app = app
        self.canvas = app.canvas
        self.widgets: list[WidgetPlacement] = []
        self.text_items: list[TextPlacement] = []
        self.after_ids: set[str] = set()
        self.background_id: int | None = None
        self._background_image: tk.PhotoImage | None = None
        self.viewport = app.viewport

    def build(self) -> None:
        pass

    def cleanup(self) -> None:
        self.cancel_callbacks()
        for placement in self.widgets:
            placement.widget.destroy()
        self.widgets.clear()
        self.canvas.unbind("<Button-1>")

    def resize(self, viewport: Viewport) -> None:
        self.viewport = viewport
        if self.background_filename:
            width = max(1, round(DESIGN_WIDTH * viewport.scale))
            height = max(1, round(DESIGN_HEIGHT * viewport.scale))
            self._background_image = self.app.image(
                "images",
                self.background_filename,
                width,
                height,
            )
            x, y = viewport.point(0, 0)
            if self.background_id is None:
                self.background_id = self.canvas.create_image(
                    x,
                    y,
                    anchor="nw",
                    image=self._background_image,
                )
                self.canvas.tag_lower(self.background_id)
            else:
                self.canvas.coords(self.background_id, x, y)
                self.canvas.itemconfigure(
                    self.background_id,
                    image=self._background_image,
                )

        for placement in self.widgets:
            x, y, width, height = viewport.rect(
                placement.x,
                placement.y,
                placement.width,
                placement.height,
            )
            placement.widget.place(x=x, y=y, width=width, height=height)
            if placement.font_size:
                placement.widget.configure(
                    font=(
                        "Arial",
                        max(8, round(placement.font_size * viewport.scale)),
                    )
                )

        for placement in self.text_items:
            x, y = viewport.point(placement.x, placement.y)
            self.canvas.coords(placement.item_id, x, y)
            self.canvas.itemconfigure(
                placement.item_id,
                font=(
                    "Arial",
                    max(8, round(placement.font_size * viewport.scale)),
                    placement.weight,
                ),
            )
        self.after_resize()

    def after_resize(self) -> None:
        pass

    def add_text(
        self,
        x: int,
        y: int,
        text: str,
        size: int,
        *,
        color: str = COLORS["white"],
        weight: str = "normal",
        anchor: str = "center",
        tags: tuple[str, ...] = (),
    ) -> int:
        item_id = self.canvas.create_text(
            x,
            y,
            text=text,
            fill=color,
            font=("Arial", size, weight),
            anchor=anchor,
            tags=tags,
        )
        self.text_items.append(TextPlacement(item_id, x, y, size, weight))
        return item_id

    def add_button(
        self,
        text: str,
        command: Callable[[], None],
        x: int,
        y: int,
        width: int,
        height: int,
        *,
        bg: str = COLORS["black"],
        fg: str = COLORS["white"],
        size: int = 20,
    ) -> tk.Button:
        button = tk.Button(
            self.app.root,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=COLORS["panel_alt"],
            activeforeground=COLORS["white"],
            relief="flat",
            borderwidth=0,
            cursor="hand2",
        )
        self.widgets.append(
            WidgetPlacement(button, x, y, width, height, font_size=size)
        )
        return button

    def schedule(self, milliseconds: int, callback: Callable[[], None]) -> str:
        callback_id = ""

        def wrapped() -> None:
            self.after_ids.discard(callback_id)
            callback()

        callback_id = self.app.root.after(milliseconds, wrapped)
        self.after_ids.add(callback_id)
        return callback_id

    def cancel_callbacks(self) -> None:
        for callback_id in tuple(self.after_ids):
            try:
                self.app.root.after_cancel(callback_id)
            except tk.TclError:
                pass
        self.after_ids.clear()

    def on_escape(self) -> None:
        pass

    def on_restart(self) -> None:
        pass


class MainMenuScreen(Screen):
    background_filename = "pre_game.png"

    def build(self) -> None:
        self.app.audio.play_background()
        self.add_text(960, 705, f"Player: {self.app.settings.last_player}", 25)
        self.add_button("Start", self._start, 560, 790, 230, 75, size=25)
        self.add_button(
            "Leaderboard",
            lambda: self.app.show(LeaderboardScreen),
            820,
            790,
            280,
            75,
            size=23,
        )
        self.add_button("Change Player", self._change_player, 1130, 790, 250, 75)
        self.add_button(
            "Settings",
            lambda: self.app.show(SettingsScreen, return_to=MainMenuScreen),
            690,
            890,
            240,
            62,
            bg=COLORS["panel"],
        )
        self.add_button("Exit", self.app.close, 990, 890, 240, 62, bg=COLORS["panel"])

    def _start(self) -> None:
        self.app.leaderboard.ensure_player(self.app.settings.last_player)
        self.app.show(LoadingScreen)

    def _change_player(self) -> None:
        value = simpledialog.askstring(
            "Player name",
            "Enter a player name:",
            initialvalue=self.app.settings.last_player,
            parent=self.app.root,
        )
        if value:
            sanitized = "".join(
                c for c in value if unicodedata.category(c)[0] != "C"
            ).strip()[:32]
            if not sanitized:
                return
            self.app.settings.last_player = sanitized
            self.app.save_settings()
            self.app.leaderboard.ensure_player(self.app.settings.last_player)
            self.app.show(MainMenuScreen)


class LoadingScreen(Screen):
    background_filename = "pre_game.png"

    def build(self) -> None:
        self.add_text(960, 820, "Loading...", 28, weight="bold")
        self.progress_background = self.canvas.create_rectangle(
            760,
            870,
            1160,
            920,
            fill=COLORS["panel"],
            outline=COLORS["white"],
            width=2,
        )
        self.progress_bar = self.canvas.create_rectangle(
            760,
            870,
            760,
            920,
            fill=COLORS["gold"],
            outline="",
        )
        self.progress = 0
        self.schedule(80, self._advance)

    def _advance(self) -> None:
        self.progress = min(100, self.progress + random.randint(8, 18))
        self._position_progress()
        if self.progress >= 100:
            self.schedule(150, lambda: self.app.show(LevelSelectScreen))
        else:
            self.schedule(80, self._advance)

    def _position_progress(self) -> None:
        x1, y1 = self.viewport.point(760, 870)
        x2, y2 = self.viewport.point(1160, 920)
        fill_x = x1 + round((x2 - x1) * self.progress / 100)
        self.canvas.coords(self.progress_background, x1, y1, x2, y2)
        self.canvas.coords(self.progress_bar, x1, y1, fill_x, y2)

    def after_resize(self) -> None:
        self._position_progress()


class LevelSelectScreen(Screen):
    background_filename = "level_select.png"

    def build(self) -> None:
        self.app.audio.play_background()
        self.add_text(
            245,
            150,
            "Choose Your Level",
            34,
            weight="bold",
        )
        buttons = (
            ("easy", COLORS["green"]),
            ("medium", COLORS["blue"]),
            ("hard", COLORS["red"]),
            ("X", COLORS["black"]),
        )
        for index, (key, color) in enumerate(buttons):
            difficulty = DIFFICULTIES[key]
            self.add_button(
                difficulty.label,
                lambda selected=key: self.app.show(
                    GameScreen,
                    difficulty_key=selected,
                ),
                220,
                290 + index * 90,
                340,
                70,
                bg=color,
                size=22,
            )
        self.add_button(
            "Main Menu",
            lambda: self.app.show(MainMenuScreen),
            675,
            900,
            260,
            65,
        )
        self.add_button(
            "Settings",
            lambda: self.app.show(SettingsScreen, return_to=LevelSelectScreen),
            970,
            900,
            230,
            65,
            bg=COLORS["panel"],
        )
        self.add_button(
            "Next Song",
            self.app.audio.next_track,
            1510,
            900,
            230,
            65,
            bg=COLORS["panel"],
        )
        self.add_text(960, 1010, "Mante Games (c) 2024", 16)

    def on_escape(self) -> None:
        self.app.show(MainMenuScreen)


class GameScreen(Screen):
    background_filename = "gameplay.png"

    def __init__(
        self,
        app: ClickerChallengeApp,
        difficulty_key: str,
        **kwargs: object,
    ) -> None:
        super().__init__(app, **kwargs)
        self.difficulty_key = difficulty_key
        self.session = GameSession(DIFFICULTIES[difficulty_key])
        self.targets: list[tk.Button] = []
        self.target_positions: list[tuple[int, int]] = []
        self._target_image: tk.PhotoImage | None = None
        self.playfield_id: int | None = None
        self.pause_overlay: int | None = None
        self.pause_text: int | None = None

    def build(self) -> None:
        if self.difficulty_key == "X":
            self.app.audio.play_impossible()
        else:
            self.app.audio.play_background()

        self.timer_text = self.add_text(1710, 55, "Time: 30s", 22, weight="bold")
        self.score_text = self.add_text(1710, 95, "Score: 0", 22, weight="bold")
        self.accuracy_text = self.add_text(1710, 135, "Accuracy: 0.0%", 18)
        self.combo_text = self.add_text(1710, 175, "Combo: 0  x1", 18)
        self.playfield_id = self.canvas.create_rectangle(
            *PLAYFIELD,
            outline=COLORS["white"],
            width=3,
        )
        self.add_button(
            "Pause",
            self.toggle_pause,
            755,
            935,
            180,
            62,
            bg=COLORS["panel"],
        )
        self.pause_button = self.widgets[-1].widget
        self.add_button(
            "Restart",
            self.restart,
            960,
            935,
            180,
            62,
            bg=COLORS["panel"],
        )
        self.add_button(
            "End Game",
            self.finish,
            1165,
            935,
            190,
            62,
            bg=COLORS["red"],
        )
        self.add_button(
            "Levels",
            lambda: self.app.show(LevelSelectScreen),
            1380,
            935,
            180,
            62,
            bg=COLORS["panel"],
        )
        self._create_targets()
        self.canvas.bind("<Button-1>", self._register_canvas_click)
        self._update_hud()
        self._schedule_timer()
        self._schedule_movement()

    def _create_targets(self) -> None:
        for index in range(self.session.difficulty.target_count):
            target = tk.Button(
                self.app.root,
                command=lambda selected=index: self._register_hit(selected),
                borderwidth=0,
                highlightthickness=0,
                relief="flat",
                cursor="hand2",
            )
            self.targets.append(target)
            self.target_positions.append(self._random_target_position())
        self._resize_targets()

    def _random_target_position(self) -> tuple[int, int]:
        x1, y1, x2, y2 = PLAYFIELD
        return random.randint(x1, x2 - TARGET_WIDTH), random.randint(y1, y2 - TARGET_HEIGHT)

    def _register_hit(self, index: int) -> None:
        if self.session.status != "active":
            return
        self.session.register_hit()
        self.app.audio.play_click()
        self.target_positions[index] = self._random_target_position()
        self._position_target(index)
        self._update_hud()

    def _register_canvas_click(self, event: tk.Event[tk.Misc]) -> None:
        if self.session.status != "active":
            return
        logical_x, logical_y = self.viewport.logical_point(event.x, event.y)
        x1, y1, x2, y2 = PLAYFIELD
        if x1 <= logical_x <= x2 and y1 <= logical_y <= y2:
            self.session.register_miss()
            self._update_hud()

    def _move_targets(self) -> None:
        if self.session.status != "active":
            return
        for index in range(len(self.targets)):
            self.target_positions[index] = self._random_target_position()
            self._position_target(index)
        self._schedule_movement()

    def _schedule_movement(self) -> None:
        self.schedule(self.session.difficulty.movement_ms, self._move_targets)

    def _tick(self) -> None:
        if self.session.status != "active":
            return
        self._update_hud()
        if self.session.remaining() <= 0:
            self.finish()
            return
        self._schedule_timer()

    def _schedule_timer(self) -> None:
        self.schedule(100, self._tick)

    def _update_hud(self) -> None:
        self.canvas.itemconfigure(
            self.timer_text,
            text=f"Time: {self.session.remaining_seconds()}s",
        )
        self.canvas.itemconfigure(self.score_text, text=f"Score: {self.session.score}")
        self.canvas.itemconfigure(
            self.accuracy_text,
            text=f"Accuracy: {self.session.accuracy:.1%}",
        )
        self.canvas.itemconfigure(
            self.combo_text,
            text=f"Combo: {self.session.combo}  x{self.session.multiplier}",
        )

    def toggle_pause(self) -> None:
        if self.session.status == "active":
            self.session.pause()
            self.cancel_callbacks()
            self.app.audio.pause()
            self.pause_button.configure(text="Resume")
            for target in self.targets:
                target.configure(state="disabled")
            self.pause_overlay = self.canvas.create_rectangle(
                620,
                400,
                1300,
                680,
                fill=COLORS["panel"],
                outline=COLORS["white"],
                width=3,
            )
            self.pause_text = self.canvas.create_text(
                960,
                540,
                text="PAUSED\nPress Escape or Resume",
                fill=COLORS["white"],
                font=("Arial", 34, "bold"),
                justify="center",
            )
            self.after_resize()
        elif self.session.status == "paused":
            self.session.resume()
            self.app.audio.resume()
            self.pause_button.configure(text="Pause")
            for target in self.targets:
                target.configure(state="normal")
            if self.pause_overlay is not None:
                self.canvas.delete(self.pause_overlay)
                self.pause_overlay = None
            if self.pause_text is not None:
                self.canvas.delete(self.pause_text)
                self.pause_text = None
            self._schedule_timer()
            self._schedule_movement()

    def restart(self) -> None:
        self.app.show(GameScreen, difficulty_key=self.difficulty_key)

    def finish(self) -> None:
        if self.session.status == "finished":
            return
        self.session.finish()
        self.cancel_callbacks()
        personal_best = self.app.leaderboard.update(
            self.app.settings.last_player,
            self.difficulty_key,
            self.session.score,
            self.session.accuracy,
            self.session.highest_combo,
        )
        self.app.show(
            ResultsScreen,
            session=self.session,
            personal_best=personal_best,
        )

    def resize(self, viewport: Viewport) -> None:
        super().resize(viewport)
        self._resize_targets()

    def after_resize(self) -> None:
        if self.playfield_id is not None:
            x1, y1 = self.viewport.point(PLAYFIELD[0], PLAYFIELD[1])
            x2, y2 = self.viewport.point(PLAYFIELD[2], PLAYFIELD[3])
            self.canvas.coords(self.playfield_id, x1, y1, x2, y2)
            self.canvas.itemconfigure(
                self.playfield_id,
                width=max(1, round(3 * self.viewport.scale)),
            )
        if self.pause_overlay is not None:
            x1, y1 = self.viewport.point(620, 400)
            x2, y2 = self.viewport.point(1300, 680)
            self.canvas.coords(self.pause_overlay, x1, y1, x2, y2)
        if self.pause_text is not None:
            x, y = self.viewport.point(960, 540)
            self.canvas.coords(self.pause_text, x, y)
            self.canvas.itemconfigure(
                self.pause_text,
                font=("Arial", max(14, round(34 * self.viewport.scale)), "bold"),
            )

    def _resize_targets(self) -> None:
        if not self.targets:
            return
        width = max(20, round(TARGET_WIDTH * self.viewport.scale))
        height = max(30, round(TARGET_HEIGHT * self.viewport.scale))
        self._target_image = self.app.image("images", "target.png", width, height)
        for index, target in enumerate(self.targets):
            target.configure(image=self._target_image)
            self._position_target(index)

    def _position_target(self, index: int) -> None:
        x, y = self.viewport.point(*self.target_positions[index])
        width = max(20, round(TARGET_WIDTH * self.viewport.scale))
        height = max(30, round(TARGET_HEIGHT * self.viewport.scale))
        self.targets[index].place(x=x, y=y, width=width, height=height)

    def cleanup(self) -> None:
        super().cleanup()
        for target in self.targets:
            target.destroy()
        self.targets.clear()

    def on_escape(self) -> None:
        self.toggle_pause()

    def on_restart(self) -> None:
        self.restart()


class ResultsScreen(Screen):
    background_filename = "level_select.png"

    def __init__(
        self,
        app: ClickerChallengeApp,
        session: GameSession,
        personal_best: bool,
        **kwargs: object,
    ) -> None:
        super().__init__(app, **kwargs)
        self.session = session
        self.personal_best = personal_best

    def build(self) -> None:
        self.app.audio.play_background()
        title = "NEW PERSONAL BEST!" if self.personal_best else "GAME OVER"
        title_color = COLORS["gold"] if self.personal_best else COLORS["white"]
        self.add_text(960, 270, title, 48, color=title_color, weight="bold")
        self.add_text(960, 370, f"Score: {self.session.score}", 38, weight="bold")
        self.add_text(
            960,
            455,
            f"Hits: {self.session.hits}    Misses: {self.session.misses}",
            24,
        )
        self.add_text(
            960,
            505,
            f"Accuracy: {self.session.accuracy:.1%}",
            24,
        )
        self.add_text(
            960,
            555,
            f"Highest combo: {self.session.highest_combo}",
            24,
        )
        self.add_button("Restart", self._restart, 590, 720, 230, 72, bg=COLORS["green"])
        self.add_button(
            "Level Select",
            lambda: self.app.show(LevelSelectScreen),
            845,
            720,
            260,
            72,
        )
        self.add_button(
            "Leaderboard",
            lambda: self.app.show(
                LeaderboardScreen,
                selected_level=self.session.difficulty.key,
            ),
            1130,
            720,
            260,
            72,
            bg=COLORS["panel"],
        )
        self.add_button(
            "Main Menu",
            lambda: self.app.show(MainMenuScreen),
            845,
            825,
            260,
            65,
            bg=COLORS["panel"],
        )

    def _restart(self) -> None:
        self.app.show(GameScreen, difficulty_key=self.session.difficulty.key)

    def on_restart(self) -> None:
        self._restart()

    def on_escape(self) -> None:
        self.app.show(LevelSelectScreen)


class LeaderboardScreen(Screen):
    background_filename = "level_select.png"

    def __init__(
        self,
        app: ClickerChallengeApp,
        selected_level: str = "easy",
        **kwargs: object,
    ) -> None:
        super().__init__(app, **kwargs)
        self.selected_level = selected_level

    def build(self) -> None:
        self.add_text(960, 125, "Leaderboard", 44, weight="bold")
        for index, key in enumerate(DIFFICULTIES):
            self.add_button(
                DIFFICULTIES[key].label.replace("Level ", "").replace(": ", " "),
                lambda selected=key: self._select_level(selected),
                430 + index * 275,
                205,
                235,
                58,
                bg=COLORS["panel_alt"] if key == self.selected_level else COLORS["panel"],
                size=17,
            )
        self.add_button(
            "Back",
            lambda: self.app.show(MainMenuScreen),
            830,
            930,
            260,
            65,
        )
        self._draw_table()

    def _select_level(self, level: str) -> None:
        self.app.show(LeaderboardScreen, selected_level=level)

    def _draw_table(self) -> None:
        headers = ("Rank", "Player", "Score", "Accuracy", "Best Combo")
        x_positions = (390, 650, 980, 1240, 1500)
        for x, header in zip(x_positions, headers):
            self.add_text(x, 320, header, 21, color=COLORS["gold"], weight="bold")
        rows = self.app.leaderboard.rankings(self.selected_level)[:10]
        if not rows:
            self.add_text(960, 520, "No scores recorded for this level yet.", 24)
            return
        for index, (name, record) in enumerate(rows, start=1):
            y = 375 + index * 47
            accuracy = (
                f"{record['accuracy']:.1%}"
                if record["accuracy"] is not None
                else "Legacy"
            )
            combo = (
                str(record["highest_combo"])
                if record["highest_combo"] is not None
                else "-"
            )
            values = (index, name, record["best_score"], accuracy, combo)
            for x, value in zip(x_positions, values):
                self.add_text(x, y, str(value), 18)

    def on_escape(self) -> None:
        self.app.show(MainMenuScreen)


class SettingsScreen(Screen):
    background_filename = "level_select.png"

    def __init__(
        self,
        app: ClickerChallengeApp,
        return_to: type[Screen] = MainMenuScreen,
        **kwargs: object,
    ) -> None:
        super().__init__(app, **kwargs)
        self.return_to = return_to

    def build(self) -> None:
        self.add_text(960, 165, "Settings", 44, weight="bold")
        self.add_text(620, 340, "Music volume", 23, anchor="w")
        self.add_text(620, 455, "Sound effects", 23, anchor="w")

        self.music_scale = tk.Scale(
            self.app.root,
            from_=0,
            to=100,
            orient="horizontal",
            showvalue=True,
            bg=COLORS["panel"],
            fg=COLORS["white"],
            troughcolor=COLORS["panel_alt"],
            highlightthickness=0,
            command=self._music_changed,
        )
        self.music_scale.set(round(self.app.settings.music_volume * 100))
        self.widgets.append(WidgetPlacement(self.music_scale, 880, 305, 420, 75))

        self.sfx_scale = tk.Scale(
            self.app.root,
            from_=0,
            to=100,
            orient="horizontal",
            showvalue=True,
            bg=COLORS["panel"],
            fg=COLORS["white"],
            troughcolor=COLORS["panel_alt"],
            highlightthickness=0,
            command=self._sfx_changed,
        )
        self.sfx_scale.set(round(self.app.settings.sfx_volume * 100))
        self.widgets.append(WidgetPlacement(self.sfx_scale, 880, 420, 420, 75))

        self.music_muted = tk.BooleanVar(value=self.app.settings.music_muted)
        self.sfx_muted = tk.BooleanVar(value=self.app.settings.sfx_muted)
        self.fullscreen = tk.BooleanVar(value=self.app.settings.fullscreen)
        self._add_checkbutton("Mute music", self.music_muted, 690, 560, self._toggle)
        self._add_checkbutton("Mute effects", self.sfx_muted, 940, 560, self._toggle)
        self._add_checkbutton("Fullscreen", self.fullscreen, 1190, 560, self._toggle)
        self.add_button("Back", self._back, 830, 760, 260, 70)

    def _add_checkbutton(
        self,
        text: str,
        variable: tk.BooleanVar,
        x: int,
        y: int,
        command: Callable[[], None],
    ) -> None:
        widget = tk.Checkbutton(
            self.app.root,
            text=text,
            variable=variable,
            command=command,
            bg=COLORS["panel"],
            fg=COLORS["white"],
            activebackground=COLORS["panel"],
            activeforeground=COLORS["white"],
            selectcolor=COLORS["black"],
            anchor="center",
        )
        self.widgets.append(WidgetPlacement(widget, x, y, 220, 60, 18))

    def _music_changed(self, value: str) -> None:
        self.app.settings.music_volume = int(float(value)) / 100
        self.app.audio.apply_settings()

    def _sfx_changed(self, value: str) -> None:
        self.app.settings.sfx_volume = int(float(value)) / 100
        self.app.audio.apply_settings()

    def _toggle(self) -> None:
        self.app.settings.music_muted = self.music_muted.get()
        self.app.settings.sfx_muted = self.sfx_muted.get()
        enabled = self.fullscreen.get()
        self.app.settings.fullscreen = enabled
        self.app.audio.apply_settings()
        self.app.set_fullscreen(enabled)

    def _back(self) -> None:
        self.app.save_settings()
        self.app.show(self.return_to)

    def on_escape(self) -> None:
        self._back()
