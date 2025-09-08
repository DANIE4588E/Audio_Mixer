import os
import re
import tkinter as tk
from tkinter import filedialog
from tkinterdnd2 import DND_FILES, TkinterDnD
import vlc

if os.name == 'nt':
    os.add_dll_directory(r"C:\Program Files\VideoLAN\VLC")

BG_COLOR = "#2e2e2e"
FRAME_BG = "#333333"
BTN_BG = "#444444"
BTN_FG = "white"
BTN_ACTIVE_BG = "#555555"
LABEL_FG = "white"
SLIDER_BG = "#444444"

class TrackFrame(tk.Frame):
    def __init__(self, parent, path, root):
        super().__init__(parent, bg=FRAME_BG, pady=5)
        self.root = root
        self.path = path
        self.start_ms = 0
        self.stop_ms = None
        self.last_pos = -1
        self.dragging = False
        self.ended = False

        # VLC player setup per track
        self.instance = vlc.Instance('--aout=directsound')
        self.player = self.instance.media_player_new()

        media = self.instance.media_new(path)
        media.parse()
        length_ms = media.get_duration()
        total_sec = max(0, length_ms // 1000)

        self.player.set_media(media)
        self.player.audio_set_volume(100)

        # End-of-media event
        em = self.player.event_manager()
        em.event_attach(vlc.EventType.MediaPlayerEndReached, self._on_end)

        # UI
        tk.Label(self, text=os.path.basename(path), width=20,
                 bg=FRAME_BG, fg=LABEL_FG).pack(side="left", padx=5)
        self.play_btn = tk.Button(self, text="▶", width=3,
                                  bg=BTN_BG, fg=BTN_FG,
                                  activebackground=BTN_ACTIVE_BG,
                                  command=self.toggle_play)
        self.play_btn.pack(side="left", padx=2)
        tk.Button(self, text="⏹", width=3,
                  bg=BTN_BG, fg=BTN_FG,
                  activebackground=BTN_ACTIVE_BG,
                  command=self.stop).pack(side="left", padx=2)
        self.vol_slider = tk.Scale(self, from_=0, to=100, orient=tk.HORIZONTAL,
                                   length=100, bg=FRAME_BG, fg=LABEL_FG,
                                   troughcolor=SLIDER_BG,
                                   command=self.change_volume)
        self.vol_slider.set(100)
        self.vol_slider.pack(side="left", padx=5)

        # Timeline slider
        self.timeline = tk.Scale(self, from_=0, to=total_sec, orient=tk.HORIZONTAL,
                                 length=200, bg=FRAME_BG, fg=LABEL_FG,
                                 troughcolor=SLIDER_BG)
        self.timeline.pack(side="left", padx=5)
        self.timeline.bind("<ButtonPress-1>", lambda e: setattr(self, 'dragging', True))
        self.timeline.bind("<ButtonRelease-1>", lambda e: self._seek())

        # Time label
        self.time_label = tk.Label(self, text="00:00/--:--",
                                   bg=FRAME_BG, fg=LABEL_FG, width=11)
        self.time_label.pack(side="left", padx=5)
        self._update_time_label(0, total_sec)

        # Numeric-only validation for entries
        vcmd = (self.register(self._validate_numeric), '%P')

        # Start entry
        self.start_entry = tk.Entry(self, width=5,
                                    validate='key', validatecommand=vcmd)
        self.start_entry.insert(0, "0")
        self.start_entry.pack(side="left", padx=2)

        # Stop entry
        self.stop_entry = tk.Entry(self, width=5,
                                   validate='key', validatecommand=vcmd)
        self.stop_entry.insert(0, "")
        self.stop_entry.pack(side="left", padx=2)

        # Bind key binding button
        self.bind_btn = tk.Button(self, text="Bind", width=6,
                                  bg=BTN_BG, fg=BTN_FG,
                                  activebackground=BTN_ACTIVE_BG,
                                  command=self.start_binding)
        self.bind_btn.pack(side="left", padx=5)
        tk.Button(self, text="✖", width=3,
                  bg=BTN_BG, fg=BTN_FG,
                  activebackground=BTN_ACTIVE_BG,
                  command=self.remove).pack(side="left", padx=5)

        # schedule timeline updates
        self.after(500, self.update_timeline)

        # global click handler to defocus entries
        self.root.bind_all('<Button-1>', self._global_click, '+')

    def _validate_numeric(self, P):
        return bool(re.match(r'^\d*\.?\d*$', P))

    def _on_end(self, event):
        if not self.ended:
            self.ended = True
            self.after(0, self.stop)

    def _global_click(self, event):
        # if click is outside entries, shift focus off
        widget = event.widget
        if widget not in (self.start_entry, self.stop_entry):
            self.play_btn.focus_set()

    def toggle_play(self):
        raw = self.start_entry.get().strip()
        if raw == "":
            start_ms = self.timeline.get() * 1000
        else:
            start_ms = int(float(raw) * 1000)
        self.start_ms = start_ms
        try:
            self.stop_ms = int(float(self.stop_entry.get()) * 1000)
        except ValueError:
            self.stop_ms = None

        vol = int(self.vol_slider.get())
        state = self.player.get_state()
        if state == vlc.State.Playing:
            self.player.pause(); self.play_btn.config(text="▶")
        elif state == vlc.State.Paused:
            self.player.play(); self.after(50, lambda: self.player.audio_set_volume(vol)); self.play_btn.config(text="⏸"); self.after(200, self.check_stop)
        else:
            self.player.stop(); self.player.play(); self.after(50, lambda: self.player.audio_set_volume(vol)); self.after(100, lambda: self.player.set_time(self.start_ms)); self.play_btn.config(text="⏸"); self.after(200, self.check_stop)

    def stop(self):
        self.ended = False
        self.player.stop(); self.play_btn.config(text="▶"); self.player.set_time(self.start_ms)
        start_sec = int(self.start_ms / 1000); total_sec = self.timeline.cget('to'); self.timeline.set(start_sec); self._update_time_label(start_sec, total_sec)

    def change_volume(self, val):
        self.player.audio_set_volume(int(val))

    def _seek(self):
        self.dragging = False
        self.player.set_time(self.timeline.get() * 1000)

    def update_timeline(self):
        length_ms = self.player.get_length(); pos_ms = self.player.get_time()
        total_sec = length_ms // 1000 if length_ms > 0 else 0
        if total_sec and self.timeline.cget('to') != total_sec:
            self.timeline.config(to=total_sec)
        if not self.dragging and pos_ms >= 0 and total_sec > 0:
            pos_sec = pos_ms // 1000
            if pos_sec != self.last_pos:
                self.last_pos = pos_sec; self.timeline.set(pos_sec); self._update_time_label(pos_sec, total_sec)
        self.after(1, self.update_timeline)

    def _update_time_label(self, pos_sec, total_sec):
        m1, s1 = divmod(int(pos_sec), 60); m2, s2 = divmod(int(total_sec), 60)
        self.time_label.config(text=f"{m1:02d}:{s1:02d}/{m2:02d}:{s2:02d}")

    def check_stop(self):
        if self.stop_ms is not None and self.player.get_time() >= self.stop_ms:
            self.stop()
        else:
            self.after(200, self.check_stop)

    def start_binding(self):
        self.bind_btn.config(text="Press…"); self.root.bind('<KeyPress>', self.finish_binding); self.root.focus_set()

    def finish_binding(self, event):
        self.root.unbind('<KeyPress>')
        key = event.keysym
        if hasattr(self, 'bound_key'):
            self.root.unbind(f'<KeyPress-{self.bound_key}>')
        self.bound_key = key
        self.root.bind(f'<KeyPress-{key}>', lambda e: self.toggle_play())
        self.bind_btn.config(text=key)

    def remove(self):
        if hasattr(self, 'bound_key'):
            self.root.unbind(f'<KeyPress-{self.bound_key}>')
        self.player.stop(); self.destroy()

class AudioPlayer(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Multi-Track Audio Mixer"); self.configure(bg=BG_COLOR); self.geometry("900x400")
        self.grid_rowconfigure(0, weight=1); self.grid_rowconfigure(1, weight=0); self.grid_columnconfigure(0, weight=1)

        top_frame = tk.Frame(self, bg=BG_COLOR)
        top_frame.grid(row=0, column=0, sticky="nsew")
        top_frame.grid_rowconfigure(0, weight=1); top_frame.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(top_frame, bg=BG_COLOR, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = tk.Scrollbar(top_frame, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.track_container = tk.Frame(self.canvas, bg=BG_COLOR)
        self.track_container.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0,0), window=self.track_container, anchor="nw")
        self.canvas.bind_all('<MouseWheel>', lambda e: self.canvas.yview_scroll(int(-1*(e.delta/120)), 'units') if self.canvas.bbox("all")[3] > self.canvas.winfo_height() else None)

        bottom_frame = tk.Frame(self, bg=BG_COLOR)
        bottom_frame.grid(row=1, column=0, sticky="ew")
        self.add_button = tk.Button(bottom_frame, text="➕ Add Track", bg=BTN_BG, fg=BTN_FG,
                                    activebackground=BTN_ACTIVE_BG, command=self.add_track)
        self.add_button.pack(side="left", padx=10, pady=10)

        self.drop_target_register(DND_FILES)
        self.dnd_bind('<<Drop>>', self.drop)

    def add_track(self):
        path = filedialog.askopenfilename(filetypes=[("Audio files", "*.mp3 *.wav *.ogg *.flac *.m4a")])
        if path:
            self._add(path)

    def drop(self, event):
        self._add(event.data.strip('{}'))

    def _add(self, path):
        frame = TrackFrame(self.track_container, path, self)
        frame.pack(fill="x", padx=10)

if __name__ == '__main__':
    AudioPlayer().mainloop()
