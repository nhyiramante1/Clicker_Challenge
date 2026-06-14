from __future__ import annotations

import logging
import random

import pygame

from .config import BACKGROUND_TRACKS, IMPOSSIBLE_TRACK
from .paths import asset_path
from .storage import Settings


class AudioManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.available = False
        self.current_track: str | None = None
        self.click_sound: pygame.mixer.Sound | None = None
        try:
            pygame.mixer.init()
            self.click_sound = pygame.mixer.Sound(
                str(asset_path("audio", "click_sound.mp3"))
            )
            self.available = True
            self.apply_settings()
        except pygame.error:
            self.available = False

    def apply_settings(self) -> None:
        if not self.available:
            return
        music_volume = 0.0 if self.settings.music_muted else self.settings.music_volume
        sfx_volume = 0.0 if self.settings.sfx_muted else self.settings.sfx_volume
        pygame.mixer.music.set_volume(music_volume)
        if self.click_sound is not None:
            self.click_sound.set_volume(sfx_volume)

    def play_music(self, filename: str, restart: bool = False) -> None:
        if not self.available:
            return
        if self.current_track == filename and pygame.mixer.music.get_busy() and not restart:
            return
        try:
            pygame.mixer.music.load(str(asset_path("audio", filename)))
            pygame.mixer.music.play(-1)
            self.current_track = filename
            self.apply_settings()
        except pygame.error as exc:
            logging.warning("Failed to load audio track %s: %s", filename, exc)

    def play_background(self) -> None:
        self.play_music(random.choice(BACKGROUND_TRACKS))

    def play_impossible(self) -> None:
        self.play_music(IMPOSSIBLE_TRACK)

    def next_track(self) -> None:
        choices = [track for track in BACKGROUND_TRACKS if track != self.current_track]
        self.play_music(random.choice(choices or list(BACKGROUND_TRACKS)), restart=True)

    def play_click(self) -> None:
        if self.available and self.click_sound is not None:
            self.click_sound.play()

    def pause(self) -> None:
        if self.available:
            pygame.mixer.music.pause()

    def resume(self) -> None:
        if self.available:
            pygame.mixer.music.unpause()

    def shutdown(self) -> None:
        if self.available:
            pygame.mixer.music.stop()
            pygame.mixer.quit()
