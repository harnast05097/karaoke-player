import os
import re
import time
import tkinter as tk
from PIL import Image, ImageTk
import pygame


class KaraokeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Python Karaoke Player")
        self.root.geometry("1024x768")

        pygame.mixer.init()

        self.songs_dir = "songs"
        self.lines_timeline = []
        self.running = False

        # Точный таймер на основе системного времени
        self.start_time = 0

        self.init_menu_ui()

    def init_menu_ui(self):
        self.clear_screen()
        self.root.configure(bg="#1e1e1e")

        tk.Label(self.root, text="Каталог песен", font=("Arial", 28, "bold"), fg="white", bg="#1e1e1e").pack(pady=40)

        songs = [f[:-4] for f in os.listdir(self.songs_dir) if f.endswith('.mp3')] if os.path.exists(
            self.songs_dir) else []

        if not songs:
            tk.Label(self.root, text="В папке 'songs' нет MP3 файлов", fg="#ff4444", bg="#1e1e1e",
                     font=("Arial", 16)).pack()
            return

        for song in songs:
            btn = tk.Button(self.root, text=song, font=("Arial", 16), width=40, bg="#333333", fg="white",
                            activebackground="#555555", activeforeground="white", bd=0, padx=10, pady=10,
                            command=lambda s=song: self.start_player(s))
            btn.pack(pady=10)

    def lrc_time_to_ms(self, time_str):
        try:
            minutes, seconds = time_str.split(':')
            seconds, hundredths = seconds.split('.')
            return (int(minutes) * 60 + int(seconds)) * 1000 + int(hundredths) * 10
        except Exception:
            return 0

    def load_lrc(self, song_name):
        self.lines_timeline = []
        lrc_path = os.path.join(self.songs_dir, f"{song_name}.lrc")
        if not os.path.exists(lrc_path):
            return

        raw_lines = []
        with open(lrc_path, 'r', encoding='utf-8') as f:
            for line in f:
                match = re.match(r'\[(\d{2}:\d{2}\.\d{2})\](.*)', line.strip())
                if match:
                    ms = self.lrc_time_to_ms(match.group(1))
                    text = match.group(2).strip()
                    raw_lines.append((ms, text))

        raw_lines.sort()

        for i, (current_ms, text) in enumerate(raw_lines):
            words = text.split()
            words_with_time = []

            if words:
                next_ms = raw_lines[i + 1][0] if i + 1 < len(raw_lines) else current_ms + 4000
                duration = max(500, next_ms - current_ms)
                word_delay = duration / len(words)

                for j, word in enumerate(words):
                    w_ms = current_ms + int(j * word_delay)
                    words_with_time.append((w_ms, word))

            self.lines_timeline.append({
                "start_ms": current_ms,
                "text": text,
                "words": words_with_time,
                "line_num": i + 1
            })

    def start_player(self, song_name):
        self.clear_screen()
        self.load_lrc(song_name)

        bg_path = os.path.join(self.songs_dir, "bg.jpg")
        if os.path.exists(bg_path):
            img = Image.open(bg_path).resize((1024, 768))
            self.bg_image = ImageTk.PhotoImage(img)
            bg_label = tk.Label(self.root, image=self.bg_image)
            bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.lyrics_text = tk.Text(self.root, font=("Arial", 22, "bold"), bg="#111111", fg="#888888",
                                   wrap="word", spacing1=15, spacing2=5, bd=0, highlightthickness=0)
        self.lyrics_text.place(relx=0.05, rely=0.1, relwidth=0.9, relheight=0.75)

        self.lyrics_text.tag_config("active_word", foreground="#00FF00", font=("Arial", 24, "bold"))
        self.lyrics_text.tag_config("active_line", foreground="white")
        self.lyrics_text.tag_config("passed_line", foreground="#555555")
        self.lyrics_text.tag_config("center", justify="center")

        self.display_all_text()

        btn_back = tk.Button(self.root, text="✖ Выход в меню", font=("Arial", 12), bg="#ff4444", fg="white",
                             bd=0, padx=10, pady=5, command=self.stop_and_menu)
        btn_back.place(relx=0.5, rely=0.9, anchor="center")

        pygame.mixer.music.load(os.path.join(self.songs_dir, f"{song_name}.mp3"))
        pygame.mixer.music.play()

        self.running = True
        # Засекаем точное системное время старта трека
        self.start_time = time.time()
        self.update_lyrics()

    def display_all_text(self):
        self.lyrics_text.config(state="normal")
        self.lyrics_text.delete("1.0", tk.END)

        self.lyrics_text.insert(tk.END, "\n\n\n\n", "center")

        for line_data in self.lines_timeline:
            line_data["index_start"] = self.lyrics_text.index(tk.END) + " linestart"
            self.lyrics_text.insert(tk.END, line_data["text"] + "\n", "center")

        self.lyrics_text.config(state="disabled")

    def update_lyrics(self):
        if not self.running:
            return

        if not pygame.mixer.music.get_busy():
            self.stop_and_menu()
            return

        # Рассчитываем миллисекунды от реального старта воспроизведения
        current_time = int((time.time() - self.start_time) * 1000)

        # Очищаем временные стили перед новым кадром анимации
        self.lyrics_text.tag_remove("active_word", "1.0", tk.END)
        self.lyrics_text.tag_remove("active_line", "1.0", tk.END)
        self.lyrics_text.tag_remove("passed_line", "1.0", tk.END)

        active_line_idx = -1
        for i, line_data in enumerate(self.lines_timeline):
            if current_time >= line_data["start_ms"]:
                active_line_idx = i

        if active_line_idx != -1:
            # Спетые строки делаем серыми
            for idx in range(active_line_idx):
                passed_line_start = self.lines_timeline[idx]["index_start"]
                self.lyrics_text.tag_add("passed_line", passed_line_start, f"{passed_line_start} lineend")

            current_line = self.lines_timeline[active_line_idx]
            line_start_idx = current_line["index_start"]

            # Текущую строку подсвечиваем белым
            self.lyrics_text.tag_add("active_line", line_start_idx, f"{line_start_idx} lineend")

            # Поиск активного слова
            words_data = current_line["words"]
            active_word_idx = -1
            for w_idx, (w_ms, _) in enumerate(words_data):
                if current_time >= w_ms:
                    active_word_idx = w_idx

            if active_word_idx != -1:
                text_before_word = " ".join([w[1] for w in words_data[:active_word_idx]])
                start_char = len(text_before_word) + (1 if text_before_word else 0)
                end_char = start_char + len(words_data[active_word_idx][1])

                w_start_pos = f"{line_start_idx} + {start_char} chars"
                w_end_pos = f"{line_start_idx} + {end_char} chars"
                self.lyrics_text.tag_add("active_word", w_start_pos, w_end_pos)

            self.lyrics_text.see(f"{line_start_idx} + 4 lines")

        self.root.after(20, self.update_lyrics)

    def stop_and_menu(self):
        self.running = False
        pygame.mixer.music.stop()
        self.init_menu_ui()

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = KaraokeApp(root)
    root.mainloop()