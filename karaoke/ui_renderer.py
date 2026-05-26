"""Модуль, отвечающий за вывод графики на экран."""
import pygame


class KaraokeRenderer:
    def __init__(self, screen, fonts):
        self.screen = screen
        self.font_main = fonts["main"]
        self.font_menu = fonts["menu"]

    def draw_background(
        self, bg_image, is_playing, alpha, width, height, dark_bg
    ):
        """Отрисовывает фоновое изображение и подложку."""
        if bg_image:
            self.screen.blit(bg_image, (0, 0))
            overlay = pygame.Surface((width, height))
            overlay.fill((15, 15, 15) if is_playing else (0, 0, 0))
            overlay.set_alpha(alpha)
            self.screen.blit(overlay, (0, 0))
        else:
            self.screen.fill(dark_bg)

    def draw_menu(self, songs_list, scroll_y, width, height, cls):
        """Отрисовывает главное меню со списком треков."""
        song_rects = []
        mouse_pos = pygame.mouse.get_pos()

        for i, song in enumerate(songs_list):
            y_pos = 120 + i * 65 + scroll_y
            rect = pygame.Rect(80, y_pos, width - 160, 50)

            if 120 <= rect.bottom and rect.top <= height - 20:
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
                    (
                        rect.x + 20,
                        rect.y + (rect.height - txt.get_height()) // 2
                    )
                )
                song_rects.append((rect, song))

        header_bg = pygame.Surface((width, 110), pygame.SRCALPHA)
        header_bg.fill((10, 10, 10, 100))
        self.screen.blit(header_bg, (0, 0))

        title = self.font_menu.render("ВЫБЕРИТЕ ПЕСНЮ:", True, cls["white"])
        self.screen.blit(title, (width // 2 - title.get_width() // 2, 40))

        if not songs_list:
            self.screen.blit(
                self.font_main.render(
                    "Папка /songs пуста!", True, (200, 50, 50)
                ),
                (100, 200)
            )
        return song_rects

    def draw_lyrics_and_button(self, lyrics, elapsed, scroll_y, height, colors):
        """Отрисовывает текст песни и кнопку возврата."""
        curr_y, active_y = 0, None
        for item in lyrics:
            is_active = (
                item["start"] <= elapsed <= item["start"] + item["duration"]
            )
            color = colors["yellow"] if is_active else (
                colors["gray"] if elapsed > item["start"] else colors["white"]
            )
            txt = self.font_main.render(item["word"], True, color)

            if is_active:
                active_y = curr_y
            if 0 <= curr_y + scroll_y <= height:
                self.screen.blit(txt, (60, curr_y + scroll_y))
            curr_y += 45

        back_rect = pygame.Rect(20, 20, 50, 40)
        is_hover = back_rect.collidepoint(pygame.mouse.get_pos())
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
            (
                back_rect.centerx - arrow.get_width() // 2,
                back_rect.centery - arrow.get_height() // 2 - 2
            )
        )
        return active_y, back_rect
