import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import sys
import threading
from datetime import datetime
from enum import Enum, auto

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


class Mode(Enum):
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()


class Theme:
    BG = "#2C3E50"
    CARD = "#34495E"
    CARD_HOVER = "#44596E"
    FG = "#ECF0F1"
    FG_DIM = "#BDC3C7"
    WHITE = "#FFFFFF"
    COLORS = {
        Mode.WORK: {"bg": "#FF6B6B", "accent": "#FF8E8E"},
        Mode.SHORT_BREAK: {"bg": "#4ECDC4", "accent": "#7EDBD5"},
        Mode.LONG_BREAK: {"bg": "#45B7D1", "accent": "#74C7DD"},
    }


class TomatoClock:
    TIMES = {
        Mode.WORK: 25,
        Mode.SHORT_BREAK: 5,
        Mode.LONG_BREAK: 15,
    }

    MODE_NAMES = {
        Mode.WORK: "专注",
        Mode.SHORT_BREAK: "短休息",
        Mode.LONG_BREAK: "长休息",
    }

    HISTORY_LIMIT = 365

    def __init__(self, root):
        self.root = root
        self.root.title("番茄钟")
        self.root.geometry("400x560")
        self.root.resizable(False, False)
        self.root.configure(bg=Theme.BG)
        self.root.eval("tk::PlaceWindow . center")

        self.mode = Mode.WORK
        self.time_left = self.TIMES[Mode.WORK] * 60
        self.running = False
        self.after_id = None
        self.completed_pomodoros = 0
        self.total_seconds = 0
        self.session_start_time = None
        self.history_data = self._load_history()
        self.history_window = None
        self._progress_arc = None

        self.build_ui()
        self.update_display()

    def _app_dir(self):
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))

    def _history_path(self):
        return os.path.join(self._app_dir(), "history.json")

    def _load_history(self):
        path = self._history_path()
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []

    def _save_history(self):
        path = self._history_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.history_data, f, ensure_ascii=False, indent=2)
        except IOError:
            pass

    def _append_history(self, mode_name, start, end, duration):
        self.history_data.append({
            "mode": mode_name,
            "start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "end": end.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_minutes": duration,
        })
        if len(self.history_data) > self.HISTORY_LIMIT:
            self.history_data = self.history_data[-self.HISTORY_LIMIT:]
        self._save_history()

    def play_sound(self, sound_type):
        if not HAS_WINSOUND:
            return
        notes = {
            "start": [(523, 200), (659, 200), (784, 200), (1047, 400)],
            "end": [(1047, 200), (784, 200), (659, 200), (523, 400)],
        }.get(sound_type)
        if not notes:
            return
        for freq, dur in notes:
            winsound.Beep(freq, dur)

    def _sound_async(self, sound_type):
        threading.Thread(target=self.play_sound, args=(sound_type,), daemon=True).start()

    def build_ui(self):
        self.main_frame = tk.Frame(self.root, bg=Theme.BG)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(
            self.main_frame,
            text="番茄钟",
            font=("Microsoft YaHei UI", 24, "bold"),
            bg=Theme.BG,
            fg=Theme.FG,
        ).pack(pady=(0, 10))

        self.mode_frame = tk.Frame(self.main_frame, bg=Theme.BG)
        self.mode_frame.pack(pady=10)

        self.mode_buttons = {}
        for mode, text in self.MODE_NAMES.items():
            btn = tk.Button(
                self.mode_frame,
                text=text,
                font=("Microsoft YaHei UI", 11),
                width=8,
                relief=tk.FLAT,
                cursor="hand2",
                command=lambda m=mode: self.switch_mode(m),
            )
            btn.pack(side=tk.LEFT, padx=5)
            self.mode_buttons[mode] = btn

        self.canvas_size = 260
        self.canvas = tk.Canvas(
            self.main_frame,
            width=self.canvas_size,
            height=self.canvas_size,
            bg=Theme.BG,
            highlightthickness=0,
        )
        self.canvas.pack(pady=20)

        center = self.canvas_size // 2
        radius = 110
        width = 12
        self.canvas.create_oval(
            center - radius,
            center - radius,
            center + radius,
            center + radius,
            outline=Theme.CARD,
            width=width,
            tags="bg",
        )
        self._progress_arc = self.canvas.create_arc(
            center - radius,
            center - radius,
            center + radius,
            center + radius,
            start=-90,
            extent=0,
            outline=Theme.COLORS[Mode.WORK]["bg"],
            width=width,
            style=tk.ARC,
            tags="progress",
        )

        self.time_label = tk.Label(
            self.canvas,
            text="25:00",
            font=("Microsoft YaHei UI", 48, "bold"),
            bg=Theme.BG,
            fg=Theme.WHITE,
        )
        self.canvas.create_window(center, center, window=self.time_label)

        self.control_frame = tk.Frame(self.main_frame, bg=Theme.BG)
        self.control_frame.pack(pady=10)

        self.start_btn = tk.Button(
            self.control_frame,
            text="开始",
            font=("Microsoft YaHei UI", 13, "bold"),
            width=10,
            relief=tk.FLAT,
            cursor="hand2",
            command=self.toggle_timer,
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.reset_btn = tk.Button(
            self.control_frame,
            text="重置",
            font=("Microsoft YaHei UI", 13),
            width=10,
            relief=tk.FLAT,
            cursor="hand2",
            command=self.reset_timer,
        )
        self.reset_btn.pack(side=tk.LEFT, padx=5)

        self.stats_frame = tk.Frame(self.main_frame, bg=Theme.BG)
        self.stats_frame.pack(pady=10)

        self.stats_label = tk.Label(
            self.stats_frame,
            text="今日完成: 0 个番茄 | 专注: 0 分钟",
            font=("Microsoft YaHei UI", 11),
            bg=Theme.BG,
            fg=Theme.FG_DIM,
        )
        self.stats_label.pack()

        self.bottom_frame = tk.Frame(self.main_frame, bg=Theme.BG)
        self.bottom_frame.pack(pady=5)

        self.history_btn = tk.Button(
            self.bottom_frame,
            text="查看历史",
            font=("Microsoft YaHei UI", 10),
            width=10,
            relief=tk.FLAT,
            cursor="hand2",
            bg=Theme.CARD,
            fg=Theme.FG_DIM,
            activebackground=Theme.CARD_HOVER,
            command=self.show_history,
        )
        self.history_btn.pack(side=tk.LEFT, padx=5)

        self.topmost_var = tk.BooleanVar(value=False)
        self.topmost_check = tk.Checkbutton(
            self.bottom_frame,
            text="始终置顶",
            font=("Microsoft YaHei UI", 10),
            bg=Theme.BG,
            fg=Theme.FG_DIM,
            selectcolor=Theme.BG,
            activebackground=Theme.BG,
            activeforeground=Theme.FG,
            variable=self.topmost_var,
            command=self.toggle_topmost,
        )
        self.topmost_check.pack(side=tk.LEFT, padx=5)

        self.update_mode_style()

    def update_mode_style(self):
        colors = Theme.COLORS[self.mode]
        for mode, btn in self.mode_buttons.items():
            if mode == self.mode:
                btn.config(
                    bg=Theme.COLORS[mode]["bg"],
                    fg=Theme.WHITE,
                    activebackground=Theme.COLORS[mode]["accent"],
                )
            else:
                btn.config(
                    bg=Theme.CARD, fg=Theme.FG_DIM, activebackground=Theme.CARD_HOVER
                )

        self.start_btn.config(
            bg=colors["bg"], fg=Theme.WHITE, activebackground=colors["accent"]
        )
        self.reset_btn.config(
            bg=Theme.CARD, fg=Theme.WHITE, activebackground=Theme.CARD_HOVER
        )
        self.canvas.itemconfig(self._progress_arc, outline=colors["bg"])

    def draw_progress(self):
        total_time = self.TIMES[self.mode] * 60
        progress = 1 - (self.time_left / total_time)
        self.canvas.itemconfig(self._progress_arc, extent=progress * 360)

    def update_display(self):
        minutes, seconds = divmod(self.time_left, 60)
        text = f"{minutes:02d}:{seconds:02d}"
        self.time_label.config(text=text)
        self.draw_progress()
        self.root.title(
            f"{self.MODE_NAMES[self.mode]} {text} - 番茄钟"
        )

    def switch_mode(self, mode):
        self._stop_timer()
        self.mode = mode
        self.time_left = self.TIMES[mode] * 60
        self.start_btn.config(text="开始")
        self.session_start_time = None
        self.update_mode_style()
        self.update_display()

    def toggle_timer(self):
        if self.running:
            self._stop_timer()
            self.start_btn.config(text="继续")
        else:
            self.running = True
            self.start_btn.config(text="暂停")
            if self.session_start_time is None:
                self.session_start_time = datetime.now()
                self._sound_async("start")
            self._schedule_tick()

    def reset_timer(self):
        self._stop_timer()
        self.time_left = self.TIMES[self.mode] * 60
        self.start_btn.config(text="开始")
        self.session_start_time = None
        self.update_display()

    def _stop_timer(self):
        self.running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def _schedule_tick(self):
        if not self.running:
            return
        self.after_id = self.root.after(1000, self.tick)

    def tick(self):
        if not self.running:
            return
        self.time_left -= 1
        self.total_seconds += 1
        self.update_display()
        if self.time_left <= 0:
            self.running = False
            self.after_id = None
            self.on_timer_complete()
        else:
            self._schedule_tick()

    def on_timer_complete(self):
        self.start_btn.config(text="开始")
        end_time = datetime.now()
        is_work = self.mode == Mode.WORK

        if is_work:
            self.completed_pomodoros += 1
            self.total_seconds += self.TIMES[Mode.WORK] * 60 - self.total_seconds % 60

        mode_name = self.MODE_NAMES[self.mode]
        self.stats_label.config(
            text=f"今日完成: {self.completed_pomodoros} 个番茄 | 专注: {self.total_seconds // 60} 分钟"
        )

        if self.session_start_time:
            self._append_history(
                mode_name, self.session_start_time, end_time, self.TIMES[self.mode]
            )

        self._sound_async("end")

        if is_work:
            messagebox.showinfo("番茄钟", "专注时间结束！休息一下吧。")
            next_mode = (
                Mode.LONG_BREAK
                if self.completed_pomodoros % 4 == 0
                else Mode.SHORT_BREAK
            )
        else:
            messagebox.showinfo("番茄钟", f"{mode_name}结束！准备开始新的专注吧。")
            next_mode = Mode.WORK

        self.session_start_time = None
        self.switch_mode(next_mode)

    def show_history(self):
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.lift()
            self.history_window.focus_force()
            return

        self.history_window = tk.Toplevel(self.root)
        self.history_window.title("历史记录")
        self.history_window.geometry("500x400")
        self.history_window.configure(bg=Theme.BG)
        self.history_window.transient(self.root)
        self.history_window.grab_set()
        self.history_window.protocol("WM_DELETE_WINDOW", self._on_history_close)

        tk.Label(
            self.history_window,
            text="历史记录",
            font=("Microsoft YaHei UI", 16, "bold"),
            bg=Theme.BG,
            fg=Theme.FG,
        ).pack(pady=10)

        columns = ("mode", "start", "end", "duration")
        tree = ttk.Treeview(
            self.history_window, columns=columns, show="headings", height=12
        )
        tree.heading("mode", text="模式")
        tree.heading("start", text="开始时间")
        tree.heading("end", text="结束时间")
        tree.heading("duration", text="时长(分)")
        tree.column("mode", width=80, anchor="center")
        tree.column("start", width=150, anchor="center")
        tree.column("end", width=150, anchor="center")
        tree.column("duration", width=80, anchor="center")

        scrollbar = ttk.Scrollbar(
            self.history_window, orient=tk.VERTICAL, command=tree.yview
        )
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0), pady=10)
        scrollbar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 20), pady=10)

        for item in reversed(self.history_data):
            tree.insert(
                "",
                tk.END,
                values=(
                    item.get("mode", ""),
                    item.get("start", ""),
                    item.get("end", ""),
                    item.get("duration_minutes", ""),
                ),
            )

        tk.Button(
            self.history_window,
            text="关闭",
            font=("Microsoft YaHei UI", 11),
            width=10,
            relief=tk.FLAT,
            cursor="hand2",
            bg=Theme.COLORS[Mode.WORK]["bg"],
            fg=Theme.WHITE,
            activebackground=Theme.COLORS[Mode.WORK]["accent"],
            command=self._on_history_close,
        ).pack(pady=10)

    def _on_history_close(self):
        if self.history_window is not None:
            self.history_window.destroy()
            self.history_window = None

    def toggle_topmost(self):
        self.root.attributes("-topmost", self.topmost_var.get())


def main():
    root = tk.Tk()
    app = TomatoClock(root)
    root.mainloop()


if __name__ == "__main__":
    main()
