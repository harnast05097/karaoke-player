import pygame


class KaraokeRenderer:

    def __init__(self, screen, fonts):
        self.screen = screen
        self.font_main = fonts["main"]
        self.font_menu = fonts["menu"]

    def draw_background(
        self, bg_image, is_playing, alpha, width, height, dark_bg
    ):
        """Отрисовывает фоновое изображение и затемняющую подложку."""
        if not bg_image:
            self.screen.fill(dark_bg)
            return
        self.screen.blit(bg_image, (0, 0))
        overlay = pygame.Surface((width, height))
        if is_playing:
            overlay_color = (15, 15, 15)
        else:
            overlay_color = (0, 0, 0)

        overlay.fill(overlay_color)
        overlay.set_alpha(alpha)
        self.screen.blit(overlay, (0, 0))

    def draw_menu(self, songs_list, scroll_y, width, height, cls):
        """Отрисовывает главное меню со списком доступных треков."""
        song_rects = []
        mouse_pos = pygame.mouse.get_pos()

        for i, song in enumerate(songs_list):
            y_pos = 120 + i * 65 + scroll_y
            rect = pygame.Rect(80, y_pos, width - 160, 50)

            is_visible = 120 <= rect.bottom and rect.top <= height - 20
            if not is_visible:
                continue

            hover = rect.collidepoint(mouse_pos)
            rect_color = cls["hover"] if hover else cls["panel"]
            text_color = cls["yellow"] if hover else cls["white"]
            pygame.draw.rect(
                self.screen, rect_color, rect, border_radius=8
            )
            txt = self.font_main.render(f"{i + 1}. {song}", True, text_color)
            text_x = rect.x + 20
            text_y = rect.y + (rect.height - txt.get_height()) // 2
            self.screen.blit(txt, (text_x, text_y))
            song_rects.append((rect, song))

        header_bg = pygame.Surface((width, 110), pygame.SRCALPHA)
        header_bg.fill((10, 10, 10, 100))
        self.screen.blit(header_bg, (0, 0))

        title = self.font_menu.render("ВЫБЕРИТЕ ПЕСНЮ:", True, cls["white"])
        title_x = width // 2 - title.get_width() // 2
        self.screen.blit(title, (title_x, 40))
        if not songs_list:
            error_txt = self.font_main.render(
                "Папка /songs пуста!", True, (200, 50, 50)
            )
            self.screen.blit(error_txt, (100, 200))

        return song_rects

    def draw_lyrics_and_button(self, lyrics, elapse, scroll_y, height, colors):
        """Отрисовывает текст песни и кнопку «Назад»."""
        curr_y = 0
        active_y = None
        mouse_pos = pygame.mouse.get_pos()

        max_text_width = 580

        for item in lyrics:
            is_active = item["start"] <= elapse <= (
                    item["start"] + item["duration"]
            )

            if is_active:
                color = colors["yellow"]
            elif elapse > item["start"]:
                color = colors["gray"]
            else:
                color = colors["white"]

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

        # Отрисовка кнопки «Назад»
        back_rect = pygame.Rect(20, 20, 50, 40)
        is_hover = back_rect.collidepoint(mouse_pos)
        btn_color = colors["hover"] if is_hover else colors["panel"]
        arrow_color = colors["yellow"] if is_hover else colors["white"]

        pygame.draw.rect(
            self.screen, btn_color, back_rect, border_radius=5
        )

        arrow = self.font_main.render("←", True, arrow_color)
        arrow_x = back_rect.centerx - arrow.get_width() // 2
        arrow_y = back_rect.centery - arrow.get_height() // 2 - 2
        self.screen.blit(arrow, (arrow_x, arrow_y))

        return active_y, back_rect
