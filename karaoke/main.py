"""Главный управляющий модуль приложения караоке."""

import os
import sys
import pygame
from core import KaraokeCore
from ui_renderer import KaraokeRenderer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SONGS_DIR = os.path.join(BASE_DIR, "songs")
BACKGROUND_IMG = os.path.join(SONGS_DIR, "background.jpg")
SCREEN_W, SCREEN_H = 700, 600

COLORS = {
    "white": (255, 255, 255),
    "yellow": (255, 255, 0),
    "green": (0, 255, 100),
    "dark_bg": (20, 20, 20),
    "gray": (150, 150, 150),
    "panel": (40, 40, 40),
    "hover": (60, 60, 60)
}


class KaraokeApp:
    """Основной класс приложения, управляющий состояниями и циклом."""

    def __init__(self):
        self.core = KaraokeCore(SONGS_DIR)

        try:
            pygame.init()
            self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        except pygame.error as e:
            print(f"Ошибка инициализации медиасистемы: {e}")
            sys.exit(1)

        pygame.display.set_caption("Karaoke Player")

        fonts = {
            "main": pygame.font.SysFont("Segoe UI", 24, bold=True),
            "menu": pygame.font.SysFont("Segoe UI Black", 36)
        }

        self.renderer = KaraokeRenderer(self.screen, fonts)
        self.clock = pygame.time.Clock()

        self.state = "MENU"
        self.songs_list = []
        self.lyrics = []
        self.bg_image = None
        self.scroll_y = 250
        self.last_active_y = 0
        self.menu_scroll_y = 0

    def load_background(self, song_name=None):
        """Загружает фоновое изображение для меню или конкретной песни."""
        self.bg_image = None
        path = BACKGROUND_IMG

        if song_name:
            song_img_path = os.path.join(SONGS_DIR, f"{song_name}.jpg")
            if os.path.exists(song_img_path):
                path = song_img_path

        try:
            if os.path.exists(path):
                img = pygame.image.load(path)
                self.bg_image = pygame.transform.scale(
                    img, (SCREEN_W, SCREEN_H)
                )
        except pygame.error:
            pass

    def start_song(self, song_name):
        """Инициализирует и запускает воспроизведение выбранного трека."""
        self.lyrics = self.core.parse_lrc(song_name)
        self.load_background(song_name)

        try:
            mp3_path = os.path.join(SONGS_DIR, f"{song_name}.mp3")
            pygame.mixer.music.load(mp3_path)
            pygame.mixer.music.play()

            self.state = "PLAYING"
            self.scroll_y = 250
            self.last_active_y = 0
        except pygame.error as e:
            print(f"Ошибка воспроизведения трека {song_name}: {e}")
            self.state = "MENU"

    def handle_playing_logic(self, events, back_rect):
        """Обрабатывает логику окна воспроизведения и рассчитывает скролл."""
        exit_to_menu = not pygame.mixer.music.get_busy()

        mouse_pos = pygame.mouse.get_pos()
        is_hovered = (
            back_rect.collidepoint(mouse_pos)
            if back_rect else False
        )

        for event in events:
            is_back_click = (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and is_hovered
            )
            is_esc_press = (
                event.type == pygame.KEYDOWN
                and event.key == pygame.K_ESCAPE
            )

            if is_esc_press or is_back_click:
                pygame.mixer.music.stop()
                exit_to_menu = True

        if exit_to_menu:
            self.state = "MENU"
            self.load_background()
            return

        self.renderer.draw_background(
            self.bg_image,
            is_playing=True,
            alpha=160,
            width=SCREEN_W,
            height=SCREEN_H,
            dark_bg=COLORS["dark_bg"]
        )

        elapsed = pygame.mixer.music.get_pos() / 1000.0

        active_y, _ = self.renderer.draw_lyrics_and_button(
            self.lyrics, elapsed, self.scroll_y, SCREEN_H, COLORS
        )

        if active_y is not None:
            self.last_active_y = active_y

        target_scroll = 250 - self.last_active_y
        self.scroll_y += (target_scroll - self.scroll_y) * 0.1

    def run(self):
        """Основной игровой цикл приложения караоке."""
        try:
            self.load_background()
            self.songs_list = self.core.get_songs()
            song_rects, back_rect = [], None

            while True:
                events = pygame.event.get()

                for event in events:
                    if event.type == pygame.QUIT:
                        pygame.quit()
                        sys.exit()

                    if self.state == "MENU":
                        if event.type == pygame.MOUSEWHEEL:
                            self.menu_scroll_y += event.y * 30

                            limit = (len(self.songs_list) * 65) - 400
                            max_scr = max(0, limit)
                            self.menu_scroll_y = max(
                                -max_scr, min(0, self.menu_scroll_y)
                            )

                        elif (
                            event.type == pygame.MOUSEBUTTONDOWN
                            and event.button == 1
                        ):
                            for rect, song in song_rects:
                                if rect.collidepoint(event.pos):
                                    self.start_song(song)

                if self.state == "MENU":
                    self.renderer.draw_background(
                        self.bg_image,
                        is_playing=False,
                        alpha=150,
                        width=SCREEN_W,
                        height=SCREEN_H,
                        dark_bg=COLORS["dark_bg"]
                    )
                    song_rects = self.renderer.draw_menu(
                        self.songs_list,
                        self.menu_scroll_y,
                        SCREEN_W,
                        SCREEN_H,
                        COLORS
                    )
                elif self.state == "PLAYING":
                    time_pos = pygame.mixer.music.get_pos() / 1000.0

                    _, back_rect = self.renderer.draw_lyrics_and_button(
                        self.lyrics,
                        time_pos,
                        self.scroll_y,
                        SCREEN_H,
                        COLORS
                    )
                    self.handle_playing_logic(events, back_rect)

                pygame.display.flip()
                self.clock.tick(30)

        except pygame.error as e:
            print(f"Сбой графического движка: {e}")
            pygame.quit()
            sys.exit(1)


if __name__ == "__main__":
    KaraokeApp().run()
