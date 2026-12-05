"""Tkinter GUI for Midimachine. Run: python3 -m midimachine.gui"""
import os, queue, random, shutil, subprocess, sys, tempfile, threading, time, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .generator import generate, STYLES, MODES, FORMS, PPQ
from .midi import write
from .synth import render
from .player import Player
from .style_editor import StyleEditor

RANDOM = "(random)"
ROLL_W, ROLL_H = 680, 300
COLORS = {"Lead": "#e0a526", "Counter": "#d1603d", "Accomp": "#5aa6d6", "Pad": "#7a6fc4",
          "Bass": "#3f8f4f", "Drums": "#8a8a8a"}

def open_file(path):
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])

def fmt(x):
    return f"{int(x) // 60}:{int(x) % 60:02d}"

def track_name(t):
    for _, _, ev in t.events:
        if ev[:2] == b"\xff\x03":
            return ev[3:].decode(errors="ignore")
    return ""

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Midimachine")
        self.resizable(False, False)
        self.outdir = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Midimachine Songs"))
        self.style_v = tk.StringVar(value=RANDOM)
        self.mode_v = tk.StringVar(value=RANDOM)
        self.form_v = tk.StringVar(value=RANDOM)
        self.bpm_v = tk.StringVar()
        self.seed_v = tk.StringVar()
        self.bars_v = tk.IntVar(value=8)
        self.hum_v = tk.DoubleVar(value=0.6)
        self.autoplay = tk.BooleanVar(value=True)
        self.loop_v = tk.BooleanVar(value=False)
        self.repeat_v = tk.BooleanVar(value=False)

        self.results = queue.Queue()
        self.songs = []            # list of song dicts, newest first (matches history order)
        self.cur = None            # song dict shown in the piano roll
        self.player = Player()
        self.playing = False
        self.pos = 0.0             # seconds into the current song
        self.started_at = 0.0      # wall-clock time playback (re)started
        self.started_pos = 0.0
        self.wavdir = tempfile.mkdtemp(prefix="midimachine_")
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self._build_menu()
        self._build()
        self.after(100, self.tick)

    # ------------------------------------------------------------ layout
    def _build_menu(self):
        # The save location is kept out of the main window (handy for demos).
        menu = tk.Menu(self)
        fm = tk.Menu(menu, tearoff=0)
        fm.add_command(label="Export WAV…", command=self.export_wav)
        fm.add_command(label="Save MIDI as…", command=self.export_mid)
        fm.add_separator()
        fm.add_command(label="Change save folder…", command=self.pick_dir)
        fm.add_command(label="Open save folder", command=lambda: self.ensure_dir() and open_file(self.outdir.get()))
        fm.add_separator()
        fm.add_command(label="Quit", command=self.quit_app)
        menu.add_cascade(label="File", menu=fm)
        sm = tk.Menu(menu, tearoff=0)
        sm.add_command(label="New custom style…", command=lambda: self.edit_style(None))
        sm.add_command(label="Edit / copy selected style…", command=lambda: self.edit_style(self.style_v.get()))
        menu.add_cascade(label="Styles", menu=sm)
        self.config(menu=menu)

    def _build(self):
        root = ttk.Frame(self, padding=12); root.grid()
        left = ttk.Frame(root); left.grid(row=0, column=0, sticky="n", padx=(0, 14))
        right = ttk.Frame(root); right.grid(row=0, column=1, sticky="n")

        ttk.Label(left, text="Midimachine", font=("TkDefaultFont", 16, "bold")).grid(columnspan=2, pady=(0, 8))
        rows = [
            ("Style", self._style_cb(left)),
            ("Scale", ttk.Combobox(left, textvariable=self.mode_v, values=[RANDOM] + list(MODES), state="readonly", width=18)),
            ("Song form", ttk.Combobox(left, textvariable=self.form_v, values=[RANDOM] + list(FORMS), state="readonly", width=18)),
            ("Tempo (bpm)", ttk.Entry(left, textvariable=self.bpm_v, width=20)),
            ("Seed", ttk.Entry(left, textvariable=self.seed_v, width=20)),
            ("Bars per section", ttk.Spinbox(left, from_=2, to=32, textvariable=self.bars_v, width=18)),
            ("Humanize", ttk.Scale(left, from_=0, to=1, variable=self.hum_v, length=150)),
        ]
        for i, (label, w) in enumerate(rows, start=1):
            ttk.Label(left, text=label).grid(row=i, column=0, sticky="w", pady=3)
            w.grid(row=i, column=1, sticky="we", pady=3)
        r = len(rows) + 1
        ttk.Label(left, text="Blank tempo/seed = automatic", foreground="#777").grid(row=r, columnspan=2, sticky="w")
        ttk.Checkbutton(left, text="Play as soon as it is ready", variable=self.autoplay).grid(row=r + 1, columnspan=2, sticky="w")
        ttk.Checkbutton(left, text="Loopable (no intro/outro)", variable=self.loop_v).grid(row=r + 2, columnspan=2, sticky="w")
        self.gen_btn = tk.Button(left, text="▶  Generate Song", font=("TkDefaultFont", 14, "bold"),
                                 bg="#3a7d2c", fg="white", activebackground="#4c9a3a",
                                 command=self.generate, height=2)
        self.gen_btn.grid(row=r + 3, columnspan=2, sticky="we", pady=(10, 4))
        self.status = ttk.Label(left, text="Ready.", foreground="#555")
        self.status.grid(row=r + 4, columnspan=2, sticky="w")

        ttk.Label(left, text="History  (★ = favourite)").grid(row=r + 5, columnspan=2, sticky="w", pady=(10, 0))
        self.hist = tk.Listbox(left, height=9, width=40, activestyle="none", exportselection=False)
        self.hist.grid(row=r + 6, columnspan=2, sticky="we")
        self.hist.bind("<<ListboxSelect>>", self.on_select)
        self.hist.bind("<Double-Button-1>", lambda e: self.play_from(0))
        hb = ttk.Frame(left); hb.grid(row=r + 7, columnspan=2, sticky="we", pady=(4, 0))
        ttk.Button(hb, text="★ Favourite", command=self.toggle_fav).pack(side="left", expand=True, fill="x")
        ttk.Button(hb, text="Export WAV…", command=self.export_wav).pack(side="left", expand=True, fill="x")

        # piano roll
        self.title_lbl = ttk.Label(right, text="No song yet. Press Generate Song.", font=("TkDefaultFont", 11, "bold"))
        self.title_lbl.grid(sticky="w")
        self.roll = tk.Canvas(right, width=ROLL_W, height=ROLL_H, bg="#1d1f24", highlightthickness=0, cursor="hand2")
        self.roll.grid(pady=(4, 2))
        self.roll.bind("<Button-1>", self.on_roll_click)
        self.legend = ttk.Frame(right); self.legend.grid(sticky="w")
        for name, col in COLORS.items():
            tk.Label(self.legend, text="■", fg=col).pack(side="left")
            ttk.Label(self.legend, text=name).pack(side="left", padx=(0, 8))

        # transport
        tp = ttk.Frame(right); tp.grid(sticky="we", pady=(8, 0))
        self.play_btn = ttk.Button(tp, text="▶ Play", width=10, command=self.toggle_play)
        self.play_btn.pack(side="left")
        ttk.Button(tp, text="■ Stop", width=8, command=self.stop).pack(side="left", padx=4)
        ttk.Checkbutton(tp, text="🔁 Repeat", variable=self.repeat_v).pack(side="left", padx=6)
        self.time_lbl = ttk.Label(tp, text="0:00 / 0:00", width=12)
        self.time_lbl.pack(side="right")
        self.seek = ttk.Scale(right, from_=0, to=1000, length=ROLL_W)
        self.seek.grid(sticky="we", pady=(4, 0))
        self.seek.bind("<ButtonRelease-1>", lambda e: self.seek_to(self.seek.get() / 1000 * self._len()))
        self._dragging = False
        self.seek.bind("<ButtonPress-1>", lambda e: setattr(self, "_dragging", True))
        self.bind("<Return>", lambda e: self.generate())
        self.bind("<space>", lambda e: self.toggle_play() if self.focus_get() is not self.hist else None)

    def _style_cb(self, parent):
        self.style_cb = ttk.Combobox(parent, textvariable=self.style_v, values=[RANDOM] + list(STYLES),
                                     state="readonly", width=18)
        return self.style_cb

    def edit_style(self, start):
        def saved(name):
            self.style_cb.config(values=[RANDOM] + list(STYLES))
            self.style_v.set(name if name else RANDOM)
            self.status.config(text=f"Style '{name}' saved." if name else "Style deleted.")
        StyleEditor(self, start_from=start if start != RANDOM else None, on_saved=saved)

    # ------------------------------------------------------------ generating
    def pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.outdir.get())
        if d:
            self.outdir.set(d)

    def ensure_dir(self):
        os.makedirs(self.outdir.get(), exist_ok=True)
        return True

    def generate(self):
        try:
            bpm = int(self.bpm_v.get()) if self.bpm_v.get().strip() else None
            seed = int(self.seed_v.get()) if self.seed_v.get().strip() else random.randrange(1_000_000)
        except ValueError:
            messagebox.showerror("Midimachine", "Tempo and seed must be whole numbers.")
            return
        self.ensure_dir()
        pick = lambda v: None if v.get() == RANDOM else v.get()
        args = (self.outdir.get(), seed, pick(self.mode_v), bpm, int(self.bars_v.get()), pick(self.style_v),
                round(self.hum_v.get(), 2), pick(self.form_v), self.loop_v.get())
        self.gen_btn.config(state="disabled", text="Composing…")
        self.status.config(text="Composing and rendering audio…")
        threading.Thread(target=self._work, args=args, daemon=True).start()

    def _work(self, outdir, seed, mode, bpm, bars, style, hum, form, loop):
        try:
            info, tracks = generate(None, seed, mode, bpm, bars, style, hum, with_tracks=True, form=form, loop=loop)
            path = os.path.join(outdir, f"{info['style']}_{seed}.mid")
            write(path, tracks)
            wav = os.path.join(self.wavdir, os.path.basename(path)[:-4] + ".wav")
            secs = render(tracks, info["bpm"], wav)
            self.results.put((dict(path=path, wav=wav, secs=secs, info=info, tracks=tracks, fav=False), None))
        except Exception as e:
            self.results.put((None, e))

    def _done(self, song, err):
        self.gen_btn.config(state="normal", text="▶  Generate Song")
        if err:
            self.status.config(text="Error.")
            messagebox.showerror("Midimachine", str(err))
            return
        self.songs.insert(0, song)
        self.hist.insert(0, self._label(song))
        self.status.config(text="Song ready.")
        self.hist.selection_clear(0, "end"); self.hist.selection_set(0)
        self.show(song)
        if self.autoplay.get():
            self.play_from(0)

    def _label(self, song):
        i = song["info"]
        star = "★ " if song["fav"] else "   "
        return f"{star}{i['style']} · {i['form']}{' loop' if i['loop'] else ''} · {i['mode']} · {i['bpm']} bpm · #{i['seed']}"

    # ------------------------------------------------------------ piano roll
    def show(self, song):
        """Draw the song in the piano roll."""
        if self.playing and song is not self.cur:
            self.stop()
        self.cur = song
        c = self.roll
        c.delete("all")
        info = song["info"]
        self.title_lbl.config(text=f"{info['style'].title()}  ·  {info['form']}  ·  {info['mode']}  ·  {info['bpm']} bpm  ·  {fmt(song['secs'])}")
        spt = 60.0 / info["bpm"] / PPQ
        scale_x = ROLL_W / song["secs"]
        melodic = [(track_name(t), t) for t in song["tracks"] if t.notes and t.channel != 9]
        pitches = [p for _, t in melodic for _, _, p, _ in t.notes]
        lo, hi = min(pitches) - 2, max(pitches) + 2
        drum_h = 26
        ph = (ROLL_H - drum_h - 6) / (hi - lo + 1)
        # bar lines
        bar_s = 4 * 60.0 / info["bpm"]
        b = 0
        while b * bar_s < song["secs"]:
            x = b * bar_s * scale_x
            c.create_line(x, 0, x, ROLL_H, fill="#2c2f36" if b % 4 else "#3a3e47")
            b += 1
        order = ["Pad", "Bass", "Accomp", "Counter", "Lead"]  # lead drawn on top
        for name, t in sorted(melodic, key=lambda nt: order.index(nt[0]) if nt[0] in order else 0):
            col = COLORS.get(name, "#cccccc")
            for s, d, p, v in t.notes:
                x0 = s * spt * scale_x; x1 = max(x0 + 1.5, (s + d) * spt * scale_x)
                y = (hi - p) * ph
                c.create_rectangle(x0, y, x1, y + max(2, ph), fill=col, outline="")
        for t in song["tracks"]:
            if t.channel == 9:
                for s, d, p, v in t.notes:
                    x = s * spt * scale_x
                    y = ROLL_H - drum_h + (p % 4) * 6
                    c.create_line(x, y, x, y + 5, fill=COLORS["Drums"])
        self.playhead = c.create_line(0, 0, 0, ROLL_H, fill="white", width=2)
        self.pos = 0.0
        self._update_time()

    def on_select(self, _e=None):
        sel = self.hist.curselection()
        if sel and self.songs[sel[0]] is not self.cur:
            self.show(self.songs[sel[0]])

    def on_roll_click(self, e):
        if self.cur:
            self.seek_to(e.x / ROLL_W * self.cur["secs"])

    # ------------------------------------------------------------ transport
    def _len(self):
        return self.cur["secs"] if self.cur else 0

    def play_from(self, pos):
        if not self.cur:
            messagebox.showinfo("Midimachine", "Generate a song first.")
            return
        pos = max(0.0, min(pos, self.cur["secs"] - 0.1))
        try:
            self.player.play(self.cur["wav"], pos)
        except Exception as e:
            messagebox.showerror("Midimachine", f"Couldn't play audio:\n{e}")
            return
        self.playing = True
        self.started_at, self.started_pos, self.pos = time.time(), pos, pos
        self.play_btn.config(text="⏸ Pause")

    def toggle_play(self):
        if self.playing:
            self.player.stop()
            self.playing = False
            self.play_btn.config(text="▶ Play")
        else:
            self.play_from(self.pos)

    def stop(self):
        self.player.stop()
        self.playing = False
        self.pos = 0.0
        self.play_btn.config(text="▶ Play")
        self._update_time()

    def seek_to(self, pos):
        self._dragging = False
        if not self.cur:
            return
        if self.playing:
            self.play_from(pos)
        else:
            self.pos = max(0.0, min(pos, self.cur["secs"]))
            self._update_time()

    def _update_time(self):
        L = self._len()
        self.time_lbl.config(text=f"{fmt(self.pos)} / {fmt(L)}")
        if L:
            x = self.pos / L * ROLL_W
            self.roll.coords(self.playhead, x, 0, x, ROLL_H)
            if not self._dragging:
                self.seek.set(1000 * self.pos / L)

    def tick(self):
        while not self.results.empty():
            self._done(*self.results.get())
        if self.playing:
            self.pos = self.started_pos + time.time() - self.started_at
            if self.pos >= self._len():
                if self.repeat_v.get():
                    self.play_from(0)
                else:
                    self.stop()
            self._update_time()
        self.after(50, self.tick)

    # ------------------------------------------------------------ favourites / export
    def toggle_fav(self):
        if not self.cur:
            return
        song = self.cur
        song["fav"] = not song["fav"]
        i = self.songs.index(song)
        self.hist.delete(i); self.hist.insert(i, self._label(song)); self.hist.selection_set(i)
        favdir = os.path.join(os.path.dirname(song["path"]), "Favourites")
        dst = os.path.join(favdir, os.path.basename(song["path"]))
        if song["fav"]:
            os.makedirs(favdir, exist_ok=True)
            shutil.copy(song["path"], dst)
            self.status.config(text="Added to favourites.")
        else:
            if os.path.exists(dst):
                os.remove(dst)
            self.status.config(text="Removed from favourites.")

    def export_wav(self):
        if not self.cur:
            messagebox.showinfo("Midimachine", "Generate a song first.")
            return
        name = os.path.basename(self.cur["path"])[:-4] + ".wav"
        dst = filedialog.asksaveasfilename(defaultextension=".wav", initialfile=name,
                                           filetypes=[("WAV audio", "*.wav")])
        if dst:
            shutil.copy(self.cur["wav"], dst)
            self.status.config(text="WAV exported.")

    def export_mid(self):
        if not self.cur:
            messagebox.showinfo("Midimachine", "Generate a song first.")
            return
        dst = filedialog.asksaveasfilename(defaultextension=".mid", initialfile=os.path.basename(self.cur["path"]),
                                           filetypes=[("MIDI file", "*.mid")])
        if dst:
            shutil.copy(self.cur["path"], dst)
            self.status.config(text="MIDI saved.")

    def quit_app(self):
        self.player.stop()
        self.destroy()

def main():
    App().mainloop()

if __name__ == "__main__":
    main()
