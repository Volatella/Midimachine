"""Tkinter GUI for Midimachine. Run: python3 -m midimachine.gui"""
import os, queue, random, subprocess, sys, tempfile, threading, time, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .generator import generate, STYLES, MODES, FORMS
from .midi import write
from .synth import render
from .player import Player

RANDOM = "(random)"

def open_file(path):
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Midimachine")
        self.resizable(False, False)
        self.outdir = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Midimachine Songs"))
        self.style_v = tk.StringVar(value=RANDOM)
        self.mode_v = tk.StringVar(value=RANDOM)
        self.bpm_v = tk.StringVar()
        self.seed_v = tk.StringVar()
        self.bars_v = tk.IntVar(value=8)
        self.hum_v = tk.DoubleVar(value=0.6)
        self.autoplay = tk.BooleanVar(value=True)
        self.form_v = tk.StringVar(value=RANDOM)
        self.loop_v = tk.BooleanVar(value=False)
        self.last = None          # last .mid path
        self.results = queue.Queue()
        self.songs = {}           # mid path -> (wav path, seconds)
        self.player = Player()
        self.play_start = None
        self.play_len = 0
        self.wavdir = tempfile.mkdtemp(prefix="midimachine_")
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

        f = ttk.Frame(self, padding=14); f.grid()
        ttk.Label(f, text="Midimachine", font=("TkDefaultFont", 16, "bold")).grid(columnspan=3, pady=(0, 10))
        rows = [
            ("Style", ttk.Combobox(f, textvariable=self.style_v, values=[RANDOM] + list(STYLES), state="readonly", width=22)),
            ("Scale", ttk.Combobox(f, textvariable=self.mode_v, values=[RANDOM] + list(MODES), state="readonly", width=22)),
            ("Song form", ttk.Combobox(f, textvariable=self.form_v, values=[RANDOM] + list(FORMS), state="readonly", width=22)),
            ("Tempo (bpm, blank = style default)", ttk.Entry(f, textvariable=self.bpm_v, width=24)),
            ("Seed (blank = random)", ttk.Entry(f, textvariable=self.seed_v, width=24)),
            ("Bars per section", ttk.Spinbox(f, from_=2, to=32, textvariable=self.bars_v, width=22)),
            ("Humanize", ttk.Scale(f, from_=0, to=1, variable=self.hum_v, length=170)),
        ]
        for i, (label, w) in enumerate(rows, start=1):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", pady=3)
            w.grid(row=i, column=1, columnspan=2, sticky="we", pady=3)
        r = len(rows) + 1
        # Save location is kept out of the main window (handy for demos); change it from the menu.
        menu = tk.Menu(self)
        fm = tk.Menu(menu, tearoff=0)
        fm.add_command(label="Change save folder…", command=self.pick_dir)
        fm.add_command(label="Open save folder", command=lambda: self.ensure_dir() and open_file(self.outdir.get()))
        fm.add_separator()
        fm.add_command(label="Quit", command=self.quit_app)
        menu.add_cascade(label="File", menu=fm)
        self.config(menu=menu)
        ttk.Checkbutton(f, text="Play as soon as it is ready", variable=self.autoplay).grid(row=r + 1, column=0, sticky="w", pady=4)
        ttk.Checkbutton(f, text="Loopable (no intro/outro)", variable=self.loop_v).grid(row=r + 1, column=1, columnspan=2, sticky="w", pady=4)

        gen = tk.Button(f, text="▶  Generate Song", font=("TkDefaultFont", 14, "bold"),
                        bg="#3a7d2c", fg="white", activebackground="#4c9a3a", command=self.generate, height=2)
        gen.grid(row=r + 2, columnspan=3, sticky="we", pady=(8, 4))
        b = ttk.Frame(f); b.grid(row=r + 3, columnspan=3, sticky="we")
        ttk.Button(b, text="▶ Play", command=self.play).pack(side="left", expand=True, fill="x")
        ttk.Button(b, text="■ Stop", command=self.stop).pack(side="left", expand=True, fill="x")

        ttk.Label(f, text="History (double-click to play)").grid(row=r + 4, columnspan=3, sticky="w", pady=(10, 0))
        self.hist = tk.Listbox(f, height=8, width=52)
        self.hist.grid(row=r + 5, columnspan=3, sticky="we")
        self.hist.bind("<Double-Button-1>", lambda e: self.play(self.hist.get(self.hist.curselection()[0]).split("  ")[0]) if self.hist.curselection() else None)
        self.status = ttk.Label(f, text="Ready.", foreground="#555")
        self.status.grid(row=r + 6, columnspan=3, sticky="w", pady=(6, 0))
        self.now = ttk.Label(f, text="Nothing playing", foreground="#555")
        self.now.grid(row=r + 7, columnspan=3, sticky="w", pady=(8, 0))
        self.prog = ttk.Progressbar(f, length=400, maximum=1000)
        self.prog.grid(row=r + 8, columnspan=3, sticky="we")
        self.gen_btn = gen
        self.after(200, self.tick)
        self.bind("<Return>", lambda e: self.generate())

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
        style = None if self.style_v.get() == RANDOM else self.style_v.get()
        mode = None if self.mode_v.get() == RANDOM else self.mode_v.get()
        args = (self.outdir.get(), seed, mode, bpm, int(self.bars_v.get()), style, round(self.hum_v.get(), 2),
                None if self.form_v.get() == RANDOM else self.form_v.get(), self.loop_v.get())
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
            self.results.put((path, wav, secs, info, seed, None))
        except Exception as e:
            self.results.put((None, None, 0, None, seed, e))

    def _done(self, path, wav, secs, info, seed, err):
        self.gen_btn.config(state="normal", text="▶  Generate Song")
        if err:
            self.status.config(text="Error.")
            messagebox.showerror("Midimachine", str(err))
            return
        self.last = path
        self.songs[path] = (wav, secs)
        desc = f"{info['style']}, {info['form']}{' loop' if info['loop'] else ''}, {info['mode']}, {info['bpm']} bpm, seed {seed}"
        self.hist.insert(0, f"{os.path.basename(path)}  ({desc})")
        self.status.config(text="Song ready.")
        if self.autoplay.get():
            self.play()

    def play(self, name=None):
        path = os.path.join(self.outdir.get(), name) if name else self.last
        if not path or path not in self.songs:
            messagebox.showinfo("Midimachine", "Generate a song first.")
            return
        wav, secs = self.songs[path]
        try:
            self.player.play(wav)
        except Exception as e:
            messagebox.showerror("Midimachine", f"Couldn't play audio:\n{e}")
            return
        self.play_start, self.play_len = time.time(), secs
        self.now_name = os.path.basename(path)

    def stop(self):
        self.player.stop()
        self.play_start = None
        self.prog["value"] = 0
        self.now.config(text="Nothing playing")

    def tick(self):
        while not self.results.empty():
            self._done(*self.results.get())
        if self.play_start:
            el = time.time() - self.play_start
            if el >= self.play_len:
                self.stop()
            else:
                self.prog["value"] = 1000 * el / self.play_len
                fmt = lambda x: f"{int(x) // 60}:{int(x) % 60:02d}"
                self.now.config(text=f"♪ Now playing: {self.now_name}   {fmt(el)} / {fmt(self.play_len)}")
        self.after(200, self.tick)

    def quit_app(self):
        self.player.stop()
        self.destroy()

def main():
    App().mainloop()

if __name__ == "__main__":
    main()
