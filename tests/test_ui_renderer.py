"""Тесты для модуля KaraokeRenderer."""
import os
import pytest
import pygame
from unittest.mock import patch
from ui_renderer import KaraokeRenderer

os.environ["SDL_VIDEODRIVER"] = "dummy"


@pytest.fixture(scope="module", autouse=True)
def init_pygame():
    """Инициализация  Pygame один раз на весь модуль."""
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def setup_renderer():
    """Данные для подготовки рендерера, виртуального экрана."""
    screen = pygame.display.set_mode((700, 600))
    fonts = {
        "main": pygame.font.SysFont("Segoe UI", 24),
        "menu": pygame.font.SysFont("Segoe UI Black", 36)
    }
    colors = {
        "white": (255, 255, 255),
        "yellow": (255, 255, 0),
        "green": (0, 255, 100),
        "dark_bg": (20, 20, 20),
        "gray": (150, 150, 150),
        "panel": (40, 40, 40),
        "hover": (60, 60, 60)
    }
    renderer = KaraokeRenderer(screen, fonts)
    return renderer, screen, colors


def test_draw_background_with_image(setup_renderer):
    """Тест отрисовки, когда передано фоновое изображение."""
    renderer, _, _ = setup_renderer
    bg_mock = pygame.Surface((700, 600))
    renderer.draw_background(
        bg_mock, is_playing=True, alpha=100,
        width=700, height=600, dark_bg=(0, 0, 0)
    )
    renderer.draw_background(
        bg_mock, is_playing=False, alpha=100,
        width=700, height=600, dark_bg=(0, 0, 0)
    )


def test_draw_background_without_image(setup_renderer):
    """Тест отрисовки сплошного цвета, если изображение отсутствует."""
    renderer, _, colors = setup_renderer
    renderer.draw_background(
        None, is_playing=False, alpha=100,
        width=700, height=600, dark_bg=colors["dark_bg"]
    )


@patch("pygame.mouse.get_pos", return_value=(0, 0))
def test_draw_menu_with_songs(mock_mouse, setup_renderer):
    """Тест генерации списка кнопок песен в меню."""
    renderer, _, colors = setup_renderer
    songs = ["Track 1", "Track 2", "Track 3"]
    rects = renderer.draw_menu(
        songs, scroll_y=0, width=700, height=600, cls=colors
    )
    assert len(rects) == 3
    assert rects[0][1] == "Track 1"
    assert rects[2][1] == "Track 3"
    assert isinstance(rects[0][0], pygame.Rect)


@patch("pygame.mouse.get_pos", return_value=(100, 140))
def test_draw_menu_song_hover(mock_mouse, setup_renderer):
    """Тест меню с наведением курсора мыши на первую песню."""
    renderer, _, colors = setup_renderer
    songs = ["Track 1"]
    rects = renderer.draw_menu(
        songs, scroll_y=0, width=700, height=600, cls=colors
    )
    assert len(rects) == 1


def test_draw_menu_empty_list(setup_renderer):
    """Тест отрисовки меню при пустом списке доступных треков."""
    renderer, _, colors = setup_renderer
    rects = renderer.draw_menu(
        [], scroll_y=0, width=700, height=600, cls=colors
    )
    assert rects == []


@patch("pygame.mouse.get_pos", return_value=(0, 0))
def test_draw_lyrics_timings(mock_mouse, setup_renderer):
    """Тест изменения цвета строк караоке от времени."""
    renderer, _, colors = setup_renderer
    lyrics = [
        {"start": 10.0, "word": "First line", "duration": 2.0},
        {"start": 20.0, "word": "Second line", "duration": 2.0}
    ]

    active_y, _ = renderer.draw_lyrics_and_button(
        lyrics, elapsed=5.0, scroll_y=250, height=600, colors=colors
    )
    assert active_y is None

    active_y, _ = renderer.draw_lyrics_and_button(
        lyrics, elapsed=11.0, scroll_y=250, height=600, colors=colors
    )
    assert active_y == 0

    active_y, _ = renderer.draw_lyrics_and_button(
        lyrics, elapsed=21.0, scroll_y=250, height=600, colors=colors
    )
    assert active_y == 45
