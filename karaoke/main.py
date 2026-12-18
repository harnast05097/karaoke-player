import os
import sys
import logging
import pygame
import sounddevice as sd
import soundfile as sf
import numpy as np
import random
from core import KaraokeCore
from ui_renderer import KaraokeRenderer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SONGS_DIR = os.path.join(BASE_DIR, "songs")
BACKGROUND_IMG = os.path.join(SONGS_DIR, "background.jpg")
RECORD_DIR = os.path.join(SONGS_DIR, "recordings")
os.makedirs(RECORD_DIR, exist_ok=True)

logger = logging.getLogger(__name__)


def configure_logging():
    """Настраивает вывод ошибок в консоль и файл karaoke.log."""
    log_path = os.path.join(BASE_DIR, "karaoke.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_path, encoding="utf-8"),
        ],
    )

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
    def __init__(self):
        self.core = KaraokeCore(SONGS_DIR)
        self.speed_factor = 1.0
        self.pitch_factor = 0
        self.stream = None
        try:
            pygame.init()
            self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        except pygame.error as e:
            logger.exception("Ошибка инициализации медиасистемы")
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

        self.slides = []
        self.current_slide_idx = 0
        self.slide_timer = 0
        self.slide_duration = 5000
        self.fade_alpha = 0

        self.audio_data = None
        self.sample_rate = 44100
        self.audio_position = 0

        self.current_song = ""
        self.recorded_chunks = []
        self.music_history = np.array([], dtype=np.float32)

    def shift_pitch(self, audio_chunk, semitones):
        """Сдвиг тональности."""
        if semitones == 0:
            return audio_chunk
        factor = 2.0 ** (semitones / 12.0)
        n = len(audio_chunk)
        data = np.fft.rfft(audio_chunk, axis=0)
        size = len(data)
        index = np.round(np.arange(size) / factor).astype(int)
        index = np.clip(index, 0, size - 1)
        shifted_fft = data[index]
        shifted = np.fft.irfft(shifted_fft, n, axis=0)
        max_val = np.max(np.abs(shifted))
        if max_val > 0.9:
            shifted = (shifted / max_val) * 0.9
        return shifted.astype(np.float32)

    def _audio_callback(self, indata, outdata, frames, time, status):
        if (self.audio_data is None or
                self.audio_position >= len(self.audio_data)):
            outdata.fill(0)
            self.recorded_chunks.append(indata.copy())
            return

        indices = np.arange(frames) * self.speed_factor + self.audio_position
        indices = indices.astype(np.int32)

        out_of_bounds = indices >= len(self.audio_data)
        if np.any(out_of_bounds):
            outdata.fill(0)
            self.audio_position = len(self.audio_data)
            self.recorded_chunks.append(indata.copy())
            return

        current_music = self.audio_data[indices].copy()
        current_music = self.shift_pitch(current_music, self.pitch_factor)
        outdata[:] = current_music
        self.audio_position += int(frames * self.speed_factor)

        self.music_history = np.roll(self.music_history, -frames, axis=0)
        self.music_history[-frames:] = current_music

        latency_ms = 380
        shift_samples = int((latency_ms / 1000.0) * self.sample_rate)
        past_music = self.music_history[
            -(frames + shift_samples):-shift_samples
        ]

        if len(past_music) != frames:
            past_music = current_music

        if len(past_music.shape) > 1 and past_music.shape[1] > 1:
            music_mono = np.mean(past_music, axis=1, keepdims=True)
        else:
            music_mono = past_music

        mixed_chunk = (indata * 1.0) + (music_mono * 0.1)
        mixed_chunk = np.clip(mixed_chunk, -1.0, 1.0)

        self.recorded_chunks.append(mixed_chunk)

    def load_background(self, is_playing=False):
        self.bg_image = None
        self.slides = []
        self.current_slide_idx = 0
        self.slide_timer = pygame.time.get_ticks()
        self.fade_alpha = 255

        if is_playing:
            try:
                all_files = os.listdir(SONGS_DIR)
                img_extensions = ('.jpg', '.jpeg', '.png')
                for file in all_files:
                    is_bg = file.lower() == "background.jpg"
                    if file.lower().endswith(img_extensions) and not is_bg:
                        path = os.path.join(SONGS_DIR, file)
                        try:
                            img = pygame.image.load(path).convert()
                            scaled = pygame.transform.scale(
                                img, (SCREEN_W, SCREEN_H)
                            )
                            self.slides.append(scaled)
                        except (pygame.error, OSError):
                            logger.exception("Не удалось загрузить фоновое изображение: %s", path)
                random.shuffle(self.slides)
            except FileNotFoundError:
                logger.warning("Папка с фоновыми изображениями не найдена: %s", SONGS_DIR)
            except PermissionError:
                logger.exception("Нет доступа к папке с фоновыми изображениями: %s", SONGS_DIR)
            except OSError:
                logger.exception("Не удалось прочитать папку с фоновыми изображениями: %s", SONGS_DIR)

        if not self.slides and os.path.exists(BACKGROUND_IMG):
            try:
                img = pygame.image.load(BACKGROUND_IMG).convert()
                self.slides.append(
                    pygame.transform.scale(img, (SCREEN_W, SCREEN_H))
                )
            except (pygame.error, OSError):
                logger.exception("Не удалось загрузить стандартный фон: %s", BACKGROUND_IMG)

        if self.slides:
            self.bg_image = self.slides[0]

    def update_slideshow(self):
        if len(self.slides) <= 1:
            if self.slides:
                self.bg_image = self.slides[0]
            return

        now = pygame.time.get_ticks()
        if now - self.slide_timer > self.slide_duration:
            self.slide_timer = now
            self.current_slide_idx = (
                (self.current_slide_idx + 1) % len(self.slides)
            )
            self.fade_alpha = 0

        if self.fade_alpha < 255:
            self.fade_alpha = min(255, self.fade_alpha + 15)

        next_img = self.slides[self.current_slide_idx]
        prev_img = self.slides[
            (self.current_slide_idx - 1) % len(self.slides)
        ]

        self.bg_image = prev_img.copy()
        temp_surface = next_img.copy()
        temp_surface.set_alpha(self.fade_alpha)
        self.bg_image.blit(temp_surface, (0, 0))

    def start_song(self, song_name):
        self.lyrics = self.core.parse_lrc(song_name)
        self.load_background(is_playing=True)
        self.speed_factor = 1.0
        self.pitch_factor = 0
        self.audio_position = 0
        self.current_song = song_name
        self.recorded_chunks = []

        try:
            if self.stream:
                self.stream.stop()
                self.stream.close()

            mp3_path = os.path.join(SONGS_DIR, f"{song_name}.mp3")
            self.audio_data, self.sample_rate = sf.read(mp3_path)

            self.music_history = np.zeros(
                (self.sample_rate * 2, 2), dtype=np.float32
            )

            self.stream = sd.Stream(
                samplerate=self.sample_rate,
                blocksize=1024,
                channels=(1, 2),
                callback=self._audio_callback
            )
            self.stream.start()

            self.state = "PLAYING"
            self.scroll_y = 250
            self.last_active_y = 0
        except (
            OSError,
            RuntimeError,
            ValueError,
            sf.LibsndfileError,
            sd.PortAudioError,
        ):
            logger.exception("Ошибка воспроизведения трека %s", song_name)
            self.state = "MENU"

    def save_recording(self):
        if not self.recorded_chunks:
            return
        try:
            final_mix = np.concatenate(self.recorded_chunks, axis=0)
            filename = f"rec_{self.current_song}.wav"
            save_path = os.path.join(RECORD_DIR, filename)
            sf.write(save_path, final_mix, self.sample_rate)
            logger.info("Запись сохранена: %s", save_path)
        except (OSError, ValueError, sf.LibsndfileError):
            logger.exception("Не удалось сохранить запись для песни %s", self.current_song)
        self.recorded_chunks = []

    def handle_playing_logic(self, events, back_rect):
        exit_to_menu = (self.audio_data is not None and
                        self.audio_position >= len(self.audio_data))

        mouse_pos = pygame.mouse.get_pos()
        is_hovered = back_rect.collidepoint(mouse_pos) if back_rect else False

        for event in events:
            match event.type:
                case pygame.MOUSEBUTTONDOWN if event.button == 1:
                    if is_hovered:
                        if self.stream:
                            self.stream.stop()
                        exit_to_menu = True
                    else:
                        match self.renderer.check_control_clicks(event.pos):
                            case "speed_up":
                                self.speed_factor = round(
                                    min(1.8, self.speed_factor + 0.2), 1
                                )
                            case "speed_down":
                                self.speed_factor = round(
                                    max(0.8, self.speed_factor - 0.2), 1
                                )
                            case "pitch_up":
                                self.pitch_factor = min(
                                    6, self.pitch_factor + 1
                                )
                            case "pitch_down":
                                self.pitch_factor = max(
                                    -6, self.pitch_factor - 1
                                )

                case pygame.KEYDOWN:
                    match event.key:
                        case pygame.K_ESCAPE:
                            if self.stream:
                                self.stream.stop()
                            exit_to_menu = True
                        case pygame.K_UP:
                            self.speed_factor = round(
                                min(1.8, self.speed_factor + 0.2), 1
                            )
                        case pygame.K_DOWN:
                            self.speed_factor = round(
                                max(0.8, self.speed_factor - 0.2), 1
                            )
                        case pygame.K_RIGHTBRACKET:
                            self.pitch_factor = min(6, self.pitch_factor + 1)
                        case pygame.K_LEFTBRACKET:
                            self.pitch_factor = max(-6, self.pitch_factor - 1)
        if exit_to_menu:
            self.save_recording()
            self.state = "MENU"
            self.audio_data = None
            self.load_background(is_playing=False)
            return

        self.update_slideshow()

        self.renderer.draw_background(
            self.bg_image,
            is_playing=True,
            alpha=160,
            width=SCREEN_W,
            height=SCREEN_H,
            dark_bg=COLORS["dark_bg"]
        )

        elapsed = self.audio_position / self.sample_rate

        active_y, new_back_rect = self.renderer.draw_lyrics_and_button(
            self.lyrics, elapsed, self.scroll_y, SCREEN_H, COLORS
        )

        if new_back_rect:
            back_rect.x, back_rect.y, back_rect.width, back_rect.height = (
                new_back_rect.x, new_back_rect.y,
                new_back_rect.width, new_back_rect.height
            )
        self.renderer.draw_audio_controls(
            self.speed_factor, self.pitch_factor, COLORS
        )
        self.renderer.draw_recording_indicator(SCREEN_H)

        if active_y is not None:
            self.last_active_y = active_y

        target_scroll = 250 - self.last_active_y
        self.scroll_y += (target_scroll - self.scroll_y) * 0.1

    def run(self):
        try:
            self.load_background(is_playing=False)
            self.songs_list = self.core.get_songs()
            song_rects = []
            back_rect = pygame.Rect(20, 20, 50, 40)

            while True:
                events = pygame.event.get()

                for event in events:
                    match event.type:
                        case pygame.QUIT:
                            if self.stream:
                                self.stream.stop()
                            pygame.quit()
                            sys.exit()

                        case pygame.MOUSEWHEEL if self.state == "MENU":
                            self.menu_scroll_y += event.y * 30
                            limit = (len(self.songs_list) * 65) - 400
                            max_scr = max(0, limit)
                            self.menu_scroll_y = max(
                                -max_scr, min(0, self.menu_scroll_y)
                            )

                        case pygame.MOUSEBUTTONDOWN if (
                                event.button == 1 and self.state == "MENU"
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
                    self.handle_playing_logic(events, back_rect)

                pygame.display.flip()
                self.clock.tick(30)

        except pygame.error as e:
            logger.exception("Сбой графического движка")
            if self.stream:
                self.stream.stop()
            pygame.quit()
            sys.exit(1)


if __name__ == "__main__":
    configure_logging()
    KaraokeApp().run()
