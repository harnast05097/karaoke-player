import os
import pytest
import pygame
import numpy as np
from unittest.mock import MagicMock, patch
from main import KaraokeApp

os.environ["SDL_VIDEODRIVER"] = "dummy"


@pytest.fixture
def app():
    """Фикстура для инициализации приложения караоке"""
    pygame.init()
    with patch('sounddevice.Stream'):
        app_instance = KaraokeApp()
        app_instance.renderer.draw_lyrics_and_button = MagicMock(
            return_value=(0, pygame.Rect(20, 20, 50, 40))
        )
        return app_instance


@patch('soundfile.read')
def test_app_start_and_play_song(mock_sf_read, app):
    """Тест успешного выбора песни и инициализации аудио-потока."""
    mock_sf_read.return_value = (np.zeros((44100, 2), dtype=np.float32), 44100)
    app.core.parse_lrc = MagicMock(
        return_value=[{"start": 1.0, "word": "Test", "duration": 2.0}]
    )
    app.load_background = MagicMock()

    with patch('sounddevice.Stream') as mock_stream:
        app.start_song("test_track")
        assert app.state == "PLAYING"
        assert mock_stream.called


@patch('pygame.display.set_mode', side_effect=pygame.error("Init Error"))
def test_init_pygame_error(mock_set_mode):
    """Тест критической ошибки инициализации Pygame (SystemExit)."""
    with pytest.raises(SystemExit) as exc_info:
        KaraokeApp()
    assert exc_info.value.code == 1


def test_handle_playing_logic_exit_by_escape(app):
    """Тест выхода из режима игры в меню по кнопке ESC."""
    app.state = "PLAYING"
    app.audio_data = np.zeros(1000)
    app.audio_position = 0
    app.stream = MagicMock()

    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    app.handle_playing_logic([event], back_rect=pygame.Rect(20, 20, 50, 40))

    assert app.stream.stop.called
    assert app.state == "MENU"


def test_handle_playing_logic_exit_by_click(app):
    """Тест выхода в меню по клику на кнопку Назад."""
    app.state = "PLAYING"
    app.audio_data = np.zeros(1000)
    app.audio_position = 0
    app.stream = MagicMock()
    back_rect = pygame.Rect(20, 20, 50, 40)

    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(25, 25))

    with patch('pygame.mouse.get_pos', return_value=(25, 25)):
        app.handle_playing_logic([event], back_rect=back_rect)

    assert app.stream.stop.called
    assert app.state == "MENU"


def test_pattern_matching_keyboard_speed_limit(app):
    """Тест лимитов разгона скорости (макс 1.8) через Pattern Matching."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP)

    # Кликаем много раз вверх, проверяя удержание верхней границы
    for _ in range(10):
        app.handle_playing_logic([event], back_rect)

    assert app.speed_factor == 1.8


def test_pattern_matching_keyboard_pitch_limit(app):
    """Тест лимитов тональности (минимум -6) через Pattern Matching."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFTBRACKET)

    for _ in range(10):
        app.handle_playing_logic([event], back_rect)

    assert app.pitch_factor == -6


def test_pattern_matching_screen_button_click(app):
    """Тест клика по экранным кнопкам через паттерны."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(520, 55))

    app.renderer.check_control_clicks = MagicMock(return_value="speed_up")

    app.handle_playing_logic([event], back_rect)
    assert app.speed_factor == 1.2


@patch('soundfile.write')
def test_save_recording_on_song_end(mock_sf_write, app):
    """Проверка автоматического сохранения записи при окончании трека."""
    app.state = "PLAYING"
    app.current_song = "test_song"
    app.audio_data = np.zeros(100)
    app.audio_position = 101  # Вышли за пределы трека
    app.recorded_chunks = [np.zeros((1024, 1), dtype=np.float32)]

    app.handle_playing_logic([], back_rect=pygame.Rect(20, 20, 50, 40))

    assert mock_sf_write.called
    assert app.state == "MENU"


def test_main_loop_quit(app):
    """Тест выхода из бесконечного цикла при закрытии окна (QUIT)."""
    pygame.event.get = MagicMock(return_value=[pygame.event.Event(pygame.QUIT)])
    app.stream = MagicMock()

    with patch('sys.exit') as mock_exit:
        app.run()
        assert mock_exit.called
        assert app.stream.stop.called

def test_audio_callback_mixing_and_stereo(app):
    """Покрывает внутренности _audio_callback (стерео-микс, сдвиг истории)."""
    app.audio_data = np.ones((44100, 2), dtype=np.float32) * 0.5
    app.audio_position = 0
    app.speed_factor = 1.0
    app.pitch_factor = 2  # Включаем питч-шифтер
    app.music_history = np.zeros((44100, 2), dtype=np.float32)

    indata = np.ones((512, 1), dtype=np.float32) * 0.2
    outdata = np.zeros((512, 2), dtype=np.float32)

    with patch.object(app, 'shift_pitch', return_value=np.ones((512, 2), dtype=np.float32) * 0.4):
        app._audio_callback(indata, outdata, 512, None, None)

    # Проверяем, что позиция сдвинулась и чанк записан
    assert app.audio_position == 512
    assert len(app.recorded_chunks) == 1


def test_pattern_matching_speed_down_limit(app):
    """Покрывает ветку нижнего лимита скорости (0.8)."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)

    # Кликаем вниз до упора
    for _ in range(5):
        app.handle_playing_logic([event], back_rect)

    assert app.speed_factor == 0.8


def test_pattern_matching_pitch_up_limit(app):
    """Покрывает ветку верхнего лимита тональности (+6)."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHTBRACKET)

    for _ in range(10):
        app.handle_playing_logic([event], back_rect)

    assert app.pitch_factor == 6


def test_start_song_missing_file(app):
    """Покрывает строки 94-106 (ошибка, если файл песни не найден или поврежден)."""
    with patch('soundfile.read', side_effect=Exception("File not found")):
        app.start_song("broken_track")
        assert app.state == "MENU"  # Должен откатиться в меню


def test_handle_playing_logic_scroll_events(app):
    """Покрывает строки 141-152 (скролл текста колесиком мыши вверх/вниз)."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)

    # Симулируем скролл вверх (button 4) и вниз (button 5)
    event_up = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=4, pos=(100, 100))
    event_down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=5, pos=(100, 100))

    app.handle_playing_logic([event_up], back_rect)
    app.handle_playing_logic([event_down], back_rect)
    # Тест проверяет, что код обработал эти события и не упал


def test_pattern_matching_all_screen_buttons(app):
    """Полностью закрывает match/case (строки 170-185) для всех кнопок экрана."""
    app.state = "PLAYING"
    back_rect = pygame.Rect(20, 20, 50, 40)
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0))

    # Проверяем кнопку "speed_down"
    app.renderer.check_control_clicks = MagicMock(return_value="speed_down")
    app.handle_playing_logic([event], back_rect)
    assert app.speed_factor == 0.8

    # Проверяем кнопку "pitch_up"
    app.renderer.check_control_clicks = MagicMock(return_value="pitch_up")
    app.handle_playing_logic([event], back_rect)
    assert app.pitch_factor == 1


def test_audio_callback_pitch_and_eof_handling(app):
    """Покрывает расчет шага питча и сдвиг позиции аудио."""
    # Создаем заведомо большой массив, чтобы не упереться в EOF
    app.audio_data = np.ones((44100, 2), dtype=np.float32)
    app.audio_position = 500
    app.speed_factor = 1.2
    app.pitch_factor = -2
    app.music_history = np.zeros((44100, 2), dtype=np.float32)

    indata = np.zeros((256, 1), dtype=np.float32)
    outdata = np.zeros((256, 2), dtype=np.float32)

    # Мокаем метод изменения питча (если он вызывается внутри),
    # чтобы он просто возвращал пустой массив нужной формы
    if hasattr(app, 'shift_pitch'):
        app.shift_pitch = MagicMock(return_value=np.zeros((256, 2), dtype=np.float32))

    app._audio_callback(indata, outdata, 256, None, None)

    # Проверяем, что позиция просто изменилась (увеличилась) после чтения фреймов
    assert app.audio_position > 500

def test_load_background_with_images(app):
        """Тест успешного поиска и загрузки фоновых картинок из папки."""
        app.state = "MENU"

        with patch('os.listdir', return_value=["pic1.png", "background.jpg"]), \
                patch('os.path.exists', return_value=True), \
                patch('pygame.image.load') as mock_load:
            # Настраиваем мок для возврата фейковой поверхности pygame
            mock_surface = pygame.Surface((10, 10))
            mock_load.return_value = mock_surface

            app.load_background(is_playing=True)
            assert len(app.slides) > 0

def test_update_slideshow_fade(app):
        """Тест процесса смены слайдов и изменения прозрачности (fade alpha)."""
        mock_surface = pygame.Surface((700, 600))
        app.slides = [mock_surface, mock_surface.copy()]
        app.current_slide_idx = 0
        app.slide_timer = pygame.time.get_ticks() - 6000  # Имитируем таймаут
        app.fade_alpha = 0

        app.update_slideshow()
        assert app.fade_alpha == 15  # Шаг анимации
        assert app.current_slide_idx == 1