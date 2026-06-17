import os
import sys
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
        self.pitch_factor = 0.0  # Изменение тональности в полутонах (например: -2, -1, 0, 1, 2)
        self.stream = None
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

        # Слайд-шоу
        self.slides = []
        self.current_slide_idx = 0
        self.slide_timer = 0
        self.slide_duration = 5000
        self.fade_alpha = 0

        # Аудиосистема и запись
        self.audio_data = None
        self.sample_rate = 44100
        self.audio_position = 0
        self.speed_factor = 1.0
        self.stream = None

        self.current_song = ""
        self.recorded_chunks = []
        self.music_history = np.array([], dtype=np.float32)

    def shift_pitch(self, audio_chunk, semitones):
        """Качественный сдвиг тональности через FFT без хрипов и искажений."""
        if semitones == 0:
            return audio_chunk

        factor = 2.0 ** (semitones / 12.0)
        n = len(audio_chunk)

        # Преобразование Фурье (переводим звук в частоты)
        fft_data = np.fft.rfft(audio_chunk, axis=0)

        # Рассчитываем новые индексы для частот
        num_freqs = len(fft_data)
        new_indices = np.round(np.arange(num_freqs) / factor).astype(int)
        new_indices = np.clip(new_indices, 0, num_freqs - 1)

        # Сдвигаем частотный спектр
        shifted_fft = fft_data[new_indices]

        # Обратное преобразование Фурье (возвращаем в аудио)
        shifted = np.fft.irfft(shifted_fft, n, axis=0)

        # Финальная нормализация громкости во избежание клиппинга
        max_val = np.max(np.abs(shifted))
        if max_val > 0.9:
            shifted = (shifted / max_val) * 0.9

        return shifted.astype(np.float32)
    def _audio_callback(self, indata, outdata, frames, time, status):
        if self.audio_data is None or self.audio_position >= len(self.audio_data):
            outdata.fill(0)
            self.recorded_chunks.append(indata.copy())
            return

        indices = np.arange(frames) * self.speed_factor + self.audio_position
        indices = indices.astype(np.int32)

        out_of_bounds = indices >= len(self.audio_data)
        indices[out_of_bounds] = 0

        current_music = self.audio_data[indices].copy()

        if np.any(out_of_bounds):
            current_music[out_of_bounds] = 0
            outdata.fill(0)
            self.audio_position = len(self.audio_data)
        else:
            # Применяем Pitch Shift
            current_music = self.shift_pitch(current_music, self.pitch_factor)
            outdata[:] = current_music
            self.audio_position += int(frames * self.speed_factor)

        # Сохранение истории
        self.music_history = np.roll(self.music_history, -frames, axis=0)
        self.music_history[-frames:] = current_music

        latency_ms = 380
        shift_samples = int((latency_ms / 1000.0) * self.sample_rate)
        past_music = self.music_history[-(frames + shift_samples):-shift_samples]
        if len(past_music) != frames:
            past_music = current_music

        if len(past_music.shape) > 1 and past_music.shape[1] > 1:
            music_mono = np.mean(past_music, axis=1, keepdims=True)
        else:
            music_mono = past_music if len(past_music.shape) == 2 else past_music[:, np.newaxis]

        # БЕЗОПАСНОЕ МИКШИРОВАНИЕ: Снизили множители, чтобы избежать клиппинга
        # Если голос будет тихим — прибавьте громкость микрофона ползунком в Windows, а не в коде!
        mixed_chunk = (indata * 1.5) + (music_mono * 0.1)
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
                    if file.lower().endswith(img_extensions) and file.lower() != "background.jpg":
                        path = os.path.join(SONGS_DIR, file)
                        img = pygame.image.load(path).convert()
                        scaled = pygame.transform.scale(img, (SCREEN_W, SCREEN_H))
                        self.slides.append(scaled)
                random.shuffle(self.slides)
            except Exception:
                pass

        if not self.slides and os.path.exists(BACKGROUND_IMG):
            try:
                img = pygame.image.load(BACKGROUND_IMG).convert()
                self.slides.append(pygame.transform.scale(img, (SCREEN_W, SCREEN_H)))
            except pygame.error:
                pass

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
            self.current_slide_idx = (self.current_slide_idx + 1) % len(self.slides)
            self.fade_alpha = 0

        if self.fade_alpha < 255:
            self.fade_alpha = min(255, self.fade_alpha + 15)

        next_img = self.slides[self.current_slide_idx]
        prev_img = self.slides[(self.current_slide_idx - 1) % len(self.slides)]

        self.bg_image = prev_img.copy()
        temp_surface = next_img.copy()
        temp_surface.set_alpha(self.fade_alpha)
        self.bg_image.blit(temp_surface, (0, 0))



    def start_song(self, song_name):
        self.lyrics = self.core.parse_lrc(song_name)
        self.load_background(is_playing=True)
        self.speed_factor = 1.0
        self.audio_position = 0
        self.current_song = song_name
        self.recorded_chunks = []

        try:
            if self.stream:
                self.stream.stop()
                self.stream.close()

            mp3_path = os.path.join(SONGS_DIR, f"{song_name}.mp3")
            self.audio_data, self.sample_rate = sf.read(mp3_path)

            if len(self.audio_data.shape) == 1:
                self.audio_data = np.column_stack((self.audio_data, self.audio_data))

            # ЖЕСТКАЯ ИНИЦИАЛИЗАЦИЯ МАССИВА ПОД СТЕРЕО (shape: [88200, 2])
            self.music_history = np.zeros((self.sample_rate * 2, 2), dtype=np.float32)

            self.stream = sd.Stream(
                samplerate=self.sample_rate,
                blocksize=1024,
                channels=(1, self.audio_data.shape[1]),
                callback=self._audio_callback
            )
            self.stream.start()

            self.state = "PLAYING"
            self.scroll_y = 250
            self.last_active_y = 0
        except Exception as e:
            print(f"Ошибка воспроизведения трека {song_name}: {e}")
            self.state = "MENU"

    def save_recording(self):
        """Склеивает чистый голос, сдвигает его и микширует с оригинальным файлом."""
        if not self.recorded_chunks:
            return

        try:
            # 1. Собираем чистый голос воедино
            voice = np.concatenate(self.recorded_chunks, axis=0)

            # 2. Компенсируем задержку Windows (сдвигаем голос назад)
            latency_ms = 350  # ЕСЛИ ГОЛОС ОПАЗДЫВАЕТ, УВЕЛИЧИВАЙТЕ ЭТО ЧИСЛО (например, до 450 или 500)
            shift_samples = int((latency_ms / 1000.0) * self.sample_rate)

            if len(voice) > shift_samples:
                voice = voice[shift_samples:]

            # 3. Загружаем чистый оригинал песни для микширования
            mp3_path = os.path.join(SONGS_DIR, f"{self.current_song}.mp3")
            music, _ = sf.read(mp3_path)

            # Переводим музыку в моно
            if len(music.shape) > 1:
                music = np.mean(music, axis=1, keepdims=True)
            else:
                music = music[:, np.newaxis]

            # 4. Выравниваем длину треков
            min_len = min(len(voice), len(music))
            voice = voice[:min_len]
            music = music[:min_len]

            # 5. Смешиваем (голос погромче, музыку на фон)
            final_mix = (voice * 3.0) + (music * 0.2)
            final_mix = np.clip(final_mix, -1.0, 1.0)

            # 6. Сохраняем финальный файл
            filename = f"rec_{self.current_song}.wav"
            save_path = os.path.join(RECORD_DIR, filename)

            sf.write(save_path, final_mix, self.sample_rate)
            print(f"Синхронизированная запись сохранена: {save_path}")
        except Exception as e:
            print(f"Не удалось сохранить запись: {e}")

        self.recorded_chunks = []
    def handle_playing_logic(self, events, back_rect):
        exit_to_menu = self.audio_data is not None and self.audio_position >= len(self.audio_data)

        mouse_pos = pygame.mouse.get_pos()
        is_hovered = back_rect.collidepoint(mouse_pos) if back_rect else False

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
                if self.stream:
                    self.stream.stop()
                exit_to_menu = True

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    self.speed_factor = round(min(1.8, self.speed_factor + 0.2), 1)
                elif event.key == pygame.K_DOWN:
                    self.speed_factor = round(max(0.8, self.speed_factor - 0.2), 1)

                    # Тональность (клавиши [ и ] )
                elif event.key == pygame.K_RIGHTBRACKET:  # Клавиша ']'
                    self.pitch_factor = min(6, self.pitch_factor + 1)  # Максимум на +6 полутонов
                elif event.key == pygame.K_LEFTBRACKET:  # Клавиша '['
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

        active_y, _ = self.renderer.draw_lyrics_and_button(
            self.lyrics, elapsed, self.scroll_y, SCREEN_H, COLORS
        )

        display_speed = round(1.0 + (self.speed_factor - 1.0) * 2.5, 1)
        display_text = str(int(display_speed)) if display_speed.is_integer() else str(display_speed)

        font = pygame.font.SysFont("Segoe UI", 20, bold=True)

        # Вывод скорости
        speed_text = font.render(f"Скорость: {display_text}x", True, COLORS["yellow"])
        self.screen.blit(speed_text, (SCREEN_W - 160, 25))

        # Вывод тональности (на 30 пикселей ниже скорости)
        pitch_sign = "+" if self.pitch_factor > 0 else ""
        pitch_text = font.render(f"Тон: {pitch_sign}{self.pitch_factor}", True, COLORS["green"])
        self.screen.blit(pitch_text, (SCREEN_W - 160, 55))

        # Индикатор записи на экране
        rec_text = font.render("• ЗАПИСЬ МИКРОФОНА", True, (255, 50, 50))
        self.screen.blit(rec_text, (20, SCREEN_H - 40))

        if active_y is not None:
            self.last_active_y = active_y

        target_scroll = 250 - self.last_active_y
        self.scroll_y += (target_scroll - self.scroll_y) * 0.1

    def run(self):
        try:
            self.load_background(is_playing=False)
            self.songs_list = self.core.get_songs()
            song_rects, back_rect = [], None

            while True:
                events = pygame.event.get()

                for event in events:
                    if event.type == pygame.QUIT:
                        if self.stream:
                            self.stream.stop()
                        pygame.quit()
                        sys.exit()

                    if self.state == "MENU":
                        if event.type == pygame.MOUSEWHEEL:
                            self.menu_scroll_y += event.y * 30
                            limit = (len(self.songs_list) * 65) - 400
                            max_scr = max(0, limit)
                            self.menu_scroll_y = max(-max_scr, min(0, self.menu_scroll_y))

                        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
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
            print(f"Сбой графического движка: {e}")
            if self.stream:
                self.stream.stop()
            pygame.quit()
            sys.exit(1)

if __name__ == "__main__":
    KaraokeApp().run()