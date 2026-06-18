"""Тесты для модуля KaraokeCore"""
import os
from core import KaraokeCore
from unittest.mock import patch


def test_get_songs_dir_creation(tmp_path):
    """Тест автоматического создания директории, если её нет."""
    test_dir = tmp_path / "new_songs_folder"
    assert not test_dir.exists()
    KaraokeCore(songs_dir=str(test_dir))
    assert test_dir.exists()


def test_get_songs_empty(tmp_path):
    """Тест получения списка песен из пустой директории."""
    core = KaraokeCore(songs_dir=str(tmp_path))
    assert core.get_songs() == []


def test_get_songs(tmp_path):
    """Должны возвращаться только .mp3 без расширения."""
    core = KaraokeCore(songs_dir=str(tmp_path))
    (tmp_path / "song1.mp3").touch()
    (tmp_path / "song2.mp3").touch()
    (tmp_path / "read.txt").touch()
    assert sorted(core.get_songs()) == ["song1", "song2"]


def test_get_songs_dir_not_exists(tmp_path):
    """Тест поведения, если директория была удалена в процессе работы."""
    core = KaraokeCore(songs_dir=str(tmp_path / "ghost_folder"))
    os.rmdir(core.songs_dir)
    assert core.get_songs() == []


def test_get_songs_file_not_found_error(tmp_path):
    """Тест перехвата ошибки FileNotFoundError при чтении списка файлов."""
    core = KaraokeCore(songs_dir=str(tmp_path))
    with patch("os.listdir", side_effect=FileNotFoundError):
        assert core.get_songs() == []


def test_parse_lrc_file_not_found(tmp_path):
    """Тест парсинга в случае отсутствия файла."""
    core = KaraokeCore(songs_dir=str(tmp_path))
    assert core.parse_lrc("non_existent_song") == []


def test_parse_lrc_valid_and_invalid_lines(tmp_path):
    """Тест парсинга корректных, пустых и поврежденных строк внутри .lrc."""
    core = KaraokeCore(songs_dir=str(tmp_path))
    lrc_content = (
        "[01:15.30] Первая строка текста\n"
        "[00:05.00] \n"
        "Невалидный текст без тайминга\n"
        "[invalid:time] Текст\n"
        "[02:00.45]Вторая строка текста"
    )
    lrc_file = tmp_path / "test_track.lrc"
    lrc_file.write_text(lrc_content, encoding='utf-8')

    result = core.parse_lrc("test_track")
    assert len(result) == 3
    assert result[0]["start"] == 75.3
    assert result[0]["word"] == "Первая строка текста"
    assert result[1]["start"] == 5.0
    assert result[1]["word"] == ""
    assert result[2]["start"] == 120.45
    assert result[2]["word"] == "Вторая строка текста"
