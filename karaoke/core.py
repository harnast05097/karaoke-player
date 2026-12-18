"""Работа с файлами: получение списка песен и парсинг текста."""
import os
import re
import logging


logger = logging.getLogger(__name__)


class KaraokeCore:
    def __init__(self, songs_dir="songs"):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.songs_dir = os.path.join(current_dir, songs_dir)
        try:
            os.makedirs(self.songs_dir, exist_ok=True)
        except OSError as error:
            logger.exception("Не удалось создать папку песен: %s", self.songs_dir)
            raise

    def get_songs(self):
        """Возвращает список доступных .mp3 файлов без расширения."""
        try:
            return [
                f[:-4] for f in os.listdir(self.songs_dir)
                if f.endswith(".mp3")
            ]
        except FileNotFoundError:
            logger.warning("Папка песен не найдена: %s", self.songs_dir)
            return []
        except PermissionError as error:
            logger.exception("Нет доступа к папке песен: %s", self.songs_dir)
            return []
        except OSError as error:
            logger.exception("Не удалось прочитать папку песен: %s", self.songs_dir)
            return []

    def parse_lrc(self, song_name):
        """Парсит .lrc файл и возвращает список строк с таймингами."""
        lyrics = []
        lrc_path = os.path.join(self.songs_dir, f"{song_name}.lrc")

        try:
            with open(lrc_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    match = re.match(r'\[(\d+):(\d+\.\d+)\](.*)', line.strip())
                    if match:
                        minutes, seconds, text = match.groups()
                        start_time = int(minutes) * 60 + float(seconds)
                        lyrics.append({
                            "start": start_time,
                            "word": text.strip(),
                        })
            for i in range(len(lyrics)):
                if i < len(lyrics) - 1:
                    lyrics[i]["duration"] = (
                        lyrics[i + 1]["start"] - lyrics[i]["start"]
                    )
                else:
                    lyrics[i]["duration"] = 5.0
        except FileNotFoundError:
            logger.warning("Файл LRC не найден: %s", lrc_path)
        except PermissionError:
            logger.exception("Нет доступа к файлу LRC: %s", lrc_path)
        except UnicodeDecodeError:
            logger.exception("Не удалось декодировать файл LRC: %s", lrc_path)
        except OSError:
            logger.exception("Не удалось прочитать файл LRC: %s", lrc_path)
        return lyrics
