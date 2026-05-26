import pygame
import os
import re
import sys

SONGS_DIR = "songs"
BACKGROUND_IMG = os.path.join("songs", "background.jpg")
SCREEN_W, SCREEN_H = 700, 600
WHITE, YELLOW, GREEN, DARK_BG, GRAY, PANEL_BG, PANEL_HOVER = (255, 255, 255), (255, 255, 0), (0, 255, 100), (20, 20,
                                                                                                             20), (150,
                                                                                                                   150,
                                                                                                                   150), (
    40, 40, 40), (60, 60, 60)


class KaraokePlayer:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Karaoke Player")
        self.font_main = pygame.font.SysFont("Segoe UI", 24, bold=True)
        self.font_menu = pygame.font.SysFont("Segoe UI Black", 36)
        self.clock = pygame.time.Clock()
        self.state = "MENU"
        self.selected_song = ""
        self.lyrics = []
        self.bg_image = None
        self.scroll_y = 250
        self.last_active_y = 0
        self.songs_list = []
        self.menu_scroll_y = 0

        os.makedirs(SONGS_DIR, exist_ok=True)

    def get_songs(self):
        return [f[:-4] for f in os.listdir(SONGS_DIR) if f.endswith(".mp3")]

    def parse_lrc(self, song_name):
        lyrics = []
        lrc_path = os.path.join(SONGS_DIR, f"{song_name}.lrc")
        if not os.path.exists(lrc_path):
            return lyrics

        with open(lrc_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                match = re.match(r'\[(\d+):(\d+\.\d+)\](.*)', line.strip())
                if match:
                    minutes, seconds, text = match.groups()
                    start_time = int(minutes) * 60 + float(seconds)
                    text = text.strip()
                    lyrics.append({"start": start_time, "word": text, "duration": 2.0})
        return lyrics

    def load_background(self, song_name=None):
        self.bg_image = None
        path = BACKGROUND_IMG
        if song_name:
            song_img_path = os.path.join(SONGS_DIR, f"{song_name}.jpg")
            if os.path.exists(song_img_path):
                path = song_img_path
        try:
            img = pygame.image.load(path)
            self.bg_image = pygame.transform.scale(img, (SCREEN_W, SCREEN_H))
        except:
            pass

    def draw_base_ui(self, alpha):
        if self.bg_image:
            self.screen.blit(self.bg_image, (0, 0))
            overlay = pygame.Surface((SCREEN_W, SCREEN_H))
            overlay.fill((15, 15, 15) if self.state == "PLAYING" else (0, 0, 0))
            overlay.set_alpha(alpha)
            self.screen.blit(overlay, (0, 0))
        else:
            self.screen.fill(DARK_BG)

    def draw_menu(self):
        self.draw_base_ui(150)
        song_rects = []
        for i, song in enumerate(self.songs_list):
            y_pos = 120 + i * 65 + self.menu_scroll_y
            rect = pygame.Rect(80, y_pos, SCREEN_W - 160, 50)

            if 120 <= rect.bottom and rect.top <= SCREEN_H - 20:
                hover = rect.collidepoint(pygame.mouse.get_pos())
                pygame.draw.rect(self.screen, PANEL_HOVER if hover else PANEL_BG, rect, border_radius=8)

                txt = self.font_main.render(f"{i + 1}. {song}", True, YELLOW if hover else WHITE)
                self.screen.blit(txt, (rect.x + 20, rect.y + (rect.height - txt.get_height()) // 2))

                song_rects.append((rect, song))

        header_bg = pygame.Surface((SCREEN_W, 110), pygame.SRCALPHA)
        header_bg.fill((10, 10, 10, 100))
        self.screen.blit(header_bg, (0, 0))

        title = self.font_menu.render("ВЫБЕРИТЕ ПЕСНЮ:", True, WHITE)
        self.screen.blit(title, (SCREEN_W // 2 - title.get_width() // 2, 40))

        if not self.songs_list:
            self.screen.blit(self.font_main.render("Папка /songs пуста!", True, (200, 50, 50)), (100, 200))

        return song_rects

    def run(self):
        self.load_background()
        self.songs_list = self.get_songs()
        song_rects = []
        while True:
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self.state == "MENU":
                    if event.type == pygame.MOUSEWHEEL:
                        self.menu_scroll_y += event.y * 30
                        max_scroll = max(0, (len(self.songs_list) * 65) - 400)
                        self.menu_scroll_y = max(-max_scroll, min(0, self.menu_scroll_y))

                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        for rect, song in song_rects:
                            if rect.collidepoint(event.pos):
                                self.start_song(song)

            if self.state == "MENU":
                song_rects = self.draw_menu()
            elif self.state == "PLAYING":
                self.play_karaoke_logic(events)

            pygame.display.flip()
            self.clock.tick(30)

    def start_song(self, song_name):
        self.selected_song, self.lyrics = song_name, self.parse_lrc(song_name)
        self.load_background(song_name)
        pygame.mixer.music.load(os.path.join(SONGS_DIR, f"{song_name}.mp3"))
        pygame.mixer.music.play()
        self.state, self.scroll_y, self.last_active_y = "PLAYING", 250, 0

    def play_karaoke_logic(self, events):
        exit_to_menu = False
        if not pygame.mixer.music.get_busy():
            exit_to_menu = True

        back_rect = pygame.Rect(20, 20, 50, 40)
        is_hovered = back_rect.collidepoint(pygame.mouse.get_pos())

        for event in events:
            if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or \
                    (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and is_hovered):
                pygame.mixer.music.stop()
                exit_to_menu = True

        if exit_to_menu:
            self.state, _ = "MENU", self.load_background()
            return

        self.draw_base_ui(160)
        elapsed = pygame.mixer.music.get_pos() / 1000.0
        curr_x, curr_y, active_y = 60, 0, None

        for item in self.lyrics:
            is_active = item["start"] <= elapsed <= item["start"] + item["duration"]
            color = YELLOW if is_active else (GRAY if elapsed > item["start"] else WHITE)

            txt = self.font_main.render(item["word"], True, color)

            if is_active:
                active_y = curr_y

            if 0 <= curr_y + self.scroll_y <= SCREEN_H:
                self.screen.blit(txt, (curr_x, curr_y + self.scroll_y))

            curr_y += 45

        if active_y is not None:
            self.last_active_y = active_y

        self.scroll_y += ((250 - self.last_active_y) - self.scroll_y) * 0.1

        pygame.draw.rect(self.screen, PANEL_HOVER if is_hovered else PANEL_BG, back_rect, border_radius=5)
        arrow_txt = self.font_main.render("←", True, YELLOW if is_hovered else WHITE)
        self.screen.blit(arrow_txt, (back_rect.centerx - arrow_txt.get_width() // 2,
                                     back_rect.centery - arrow_txt.get_height() // 2 - 2))
if __name__ == "__main__":
    KaraokePlayer().run()