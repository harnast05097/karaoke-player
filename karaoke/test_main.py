import os
import pytest
import pygame
from unittest.mock import MagicMock, patch
from main import KaraokeApp

os.environ["SDL_VIDEODRIVER"] = "dummy"


@pytest.fixture
def app():
    """Инициализация приложения."""
    with patch('pygame.mixer.music'):
        pygame.init()
        return KaraokeApp()


@patch('pygame.mixer.music.load')
@patch('pygame.mixer.music.play')
def test_app_start_and_play_song(mock_play, mock_load, app):
    """Тест успешного выбора песни и перехода в режим игры."""
    app.core.parse_lrc = MagicMock(
        return_value=[{"start": 1.0, "word": "Test", "duration": 2.0}]
    )
    app.load_background = MagicMock()
    app.start_song("test_track")
    assert app.state == "PLAYING"


@patch('pygame.display.set_mode', side_effect=pygame.error("Init Error"))
def test_init_pygame_error(mock_set_mode):
    """Тест ошибки инициализации Pygame"""
    with pytest.raises(SystemExit) as exc_info:
        KaraokeApp()
    assert exc_info.value.code == 1


def test_load_background_with_song_and_error(app):
    """Тест перехвата ошибки, если файл изображения поврежден"""
    with patch('os.path.exists', return_value=True), \
            patch('pygame.image.load', side_effect=pygame.error("Bad image")):
        app.load_background()
        app.load_background("some_song")
        assert app.bg_image is None


def test_handle_playing_logic_exit_by_escape(app):
    """Тест  выхода из режима игры по esc."""
    app.state = "PLAYING"
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)

    with patch('pygame.mixer.music.stop') as mock_stop:
        app.handle_playing_logic([event], back_rect=None)
        assert mock_stop.called
        assert app.state == "MENU"


def test_handle_playing_logic_exit_by_click(app):
    """Тест клика по кнопке Назад"""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(25, 25))

    with patch('pygame.mouse.get_pos', return_value=(25, 25)), \
            patch('pygame.mixer.music.stop') as mock_stop:
        app.handle_playing_logic([event], back_rect=back_rect)
        assert mock_stop.called
        assert app.state == "MENU"


def test_run_in_playing_state(app):
    """Проверяем, что в режиме PLAYING вызывается логика плеера."""
    app.state = "PLAYING"
    app.handle_playing_logic = MagicMock()

    pygame.event.get = MagicMock(
        side_effect=[[], [pygame.event.Event(pygame.QUIT)]]
    )

    with patch('pygame.display.flip'), patch('sys.exit'):
        app.run()
    app.handle_playing_logic.assert_called_once()


def test_main_loop_quit(app):
    """Тест закрытия приложения при QUIT."""
    pygame.event.get = MagicMock(
        return_value=[pygame.event.Event(pygame.QUIT)]
    )
    with patch('sys.exit') as mock_exit:
        app.run()
        assert mock_exit.called
