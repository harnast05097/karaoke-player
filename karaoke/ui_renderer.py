import pygame


class KaraokeRenderer:
    def __init__(self, screen, fonts):
        self.screen = screen
        self.font_main = fonts["main"]
        self.font_menu = fonts["menu"]

        self.btn_font = pygame.font.SysFont("Segoe UI", 14, bold=True)
        self.panel_rect = pygame.Rect(440, 15, 240, 85)

        self.ctrl_buttons = {
            "speed_down": pygame.Rect(455, 45, 45, 25),
            "speed_up": pygame.Rect(505, 45, 45, 25),
            "pitch_down": pygame.Rect(575, 45, 45, 25),
            "pitch_up": pygame.Rect(625, 45, 45, 25)
        }

    def draw_background(self, bg_image, is_playing, alpha, width, height,
                        dark_bg):
        if not bg_image:
            self.screen.fill(dark_bg)
            return
        self.screen.blit(bg_image, (0, 0))
        overlay = pygame.Surface((width, height))
        overlay.fill((15, 15, 15) if is_playing else (0, 0, 0))
        overlay.set_alpha(alpha)
        self.screen.blit(overlay, (0, 0))

    def draw_menu(self, songs_list, scroll_y, width, height, cls):
        song_rects = []
        mouse_pos = pygame.mouse.get_pos()

        for i, song in enumerate(songs_list):
            y_pos = 120 + i * 65 + scroll_y
            rect = pygame.Rect(80, y_pos, width - 160, 50)

            if not (120 <= rect.bottom and rect.top <= height - 20):
                continue

            hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(
                self.screen,
                cls["hover"] if hover else cls["panel"],
                rect,
                border_radius=8
            )

            txt = self.font_main.render(
                f"{i + 1}. {song}",
                True,
                cls["yellow"] if hover else cls["white"]
            )
            self.screen.blit(
                txt,
                (rect.x + 20, rect.y + (rect.height - txt.get_height()) // 2)
            )
            song_rects.append((rect, song))

        header_bg = pygame.Surface((width, 110), pygame.SRCALPHA)
        header_bg.fill((10, 10, 10, 100))
        self.screen.blit(header_bg, (0, 0))

        title = self.font_menu.render("ВЫБЕРИТЕ ПЕСНЮ:", True, cls["white"])
        self.screen.blit(title, (width // 2 - title.get_width() // 2, 40))

        if not songs_list:
            error_txt = self.font_main.render(
                "Папка /songs пуста!", True, (200, 50, 50)
            )
            self.screen.blit(error_txt, (100, 200))

        return song_rects

    def draw_lyrics_and_button(self, lyrics, elapse, scroll_y, height, colors):
        curr_y = 0
        active_y = None
        mouse_pos = pygame.mouse.get_pos()
        max_text_width = 380

        for item in lyrics:
            is_active = (item["start"] <= elapse <=
                         (item["start"] + item["duration"]))
            color = colors["yellow"] if is_active else (
                colors["gray"] if elapse > item["start"] else colors["white"]
            )

            words = item["word"].split(' ')
            lines = []
            current_line = ""

            for word in words:
                test_line = f"{current_line} {word}".strip()
                if self.font_main.size(test_line)[0] <= max_text_width:
                    current_line = test_line
                else:
                    lines.append(current_line)
                    current_line = word
            if current_line:
                lines.append(current_line)

            if is_active:
                active_y = curr_y

            for line in lines:
                txt = self.font_main.render(line, True, color)
                if 0 <= curr_y + scroll_y <= height:
                    self.screen.blit(txt, (60, curr_y + scroll_y))
                curr_y += 35
            curr_y += 15

        back_rect = pygame.Rect(20, 20, 50, 40)
        is_hover = back_rect.collidepoint(mouse_pos)
        pygame.draw.rect(
            self.screen,
            colors["hover"] if is_hover else colors["panel"],
            back_rect,
            border_radius=5
        )

        arrow = self.font_main.render(
            "←", True, colors["yellow"] if is_hover else colors["white"]
        )
        self.screen.blit(
            arrow,
            (back_rect.centerx - arrow.get_width() // 2,
             back_rect.centery - arrow.get_height() // 2 - 2)
        )

        return active_y, back_rect

    def draw_audio_controls(self, speed_factor, pitch_factor, colors):
        """Отрисовывает панель управления."""
        mouse_pos = pygame.mouse.get_pos()

        pygame.draw.rect(
            self.screen, colors["panel"], self.panel_rect, border_radius=8
        )
        pygame.draw.rect(
            self.screen, colors["gray"], self.panel_rect, width=1,
            border_radius=8
        )

        display_speed = round(1.0 + (speed_factor - 1.0) * 2.5, 1)
        if display_speed.is_integer():
            speed_str = str(int(display_speed))
        else:
            speed_str = str(display_speed)
        pitch_sign = "+" if pitch_factor > 0 else ""

        speed_lbl = self.btn_font.render(
            f"Скорость: {speed_str}x", True, colors["yellow"]
        )
        pitch_lbl = self.btn_font.render(
            f"Тон: {pitch_sign}{pitch_factor}", True, colors["green"]
        )

        self.screen.blit(speed_lbl, (450, 22))
        self.screen.blit(pitch_lbl, (575, 22))

        for btn_id, rect in self.ctrl_buttons.items():
            hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(
                self.screen,
                colors["hover"] if hover else colors["dark_bg"],
                rect,
                border_radius=4
            )
            pygame.draw.rect(
                self.screen, colors["gray"], rect, width=1, border_radius=4
            )

            sign_map = {
                "speed_down": "–", "speed_up": "+",
                "pitch_down": "–", "pitch_up": "+"
            }
            color_map = {
                "speed_down": colors["yellow"], "speed_up": colors["yellow"],
                "pitch_down": colors["green"], "pitch_up": colors["green"]
            }

            sign_txt = self.btn_font.render(
                sign_map[btn_id], True, color_map[btn_id]
            )
            self.screen.blit(
                sign_txt,
                (rect.centerx - sign_txt.get_width() // 2,
                 rect.centery - sign_txt.get_height() // 2 - 1)
            )

    def check_control_clicks(self, pos):
        for btn_id, rect in self.ctrl_buttons.items():
            if rect.collidepoint(pos):
                return btn_id
        return None

    def draw_recording_indicator(self, height):
        font = pygame.font.SysFont("Segoe UI", 20, bold=True)
        rec_text = font.render("• ЗАПИСЬ МИКРОФОНА", True, (255, 50, 50))
        self.screen.blit(rec_text, (20, height - 40))
