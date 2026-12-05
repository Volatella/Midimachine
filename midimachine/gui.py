"""Tkinter GUI for Midimachine. Run: python3 -m midimachine.gui"""
import os, random, subprocess, sys, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .generator import generate, STYLES, MODES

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
        self.last = None

        f = ttk.Frame(self, padding=14); f.grid()
        ttk.Label(f, text="Midimachine", font=("TkDefaultFont", 16, "bold")).grid(columnspan=3, pady=(0, 10))
        rows = [
            ("Style", ttk.Combobox(f, textvariable=self.style_v, values=[RANDOM] + list(STYLES), state="readonly", width=22)),
            ("Scale", ttk.Combobox(f, textvariable=self.mode_v, values=[RANDOM] + list(MODES), state="readonly", width=22)),
            ("Tempo (bpm, blank = style default)", ttk.Entry(f, textvariable=self.bpm_v, width=24)),
            ("Seed (blank = random)", ttk.Entry(f, textvariable=self.seed_v, width=24)),
            ("Bars per section", ttk.Spinbox(f, from_=2, to=32, textvariable=self.bars_v, width=22)),
            ("Humanize", ttk.Scale(f, from_=0, to=1, variable=self.hum_v, length=170)),
        ]
        for i, (label, w) in enumerate(rows, start=1):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", pady=3)
            w.grid(row=i, column=1, columnspan=2, sticky="we", pady=3)
        r = len(rows) + 1
        ttk.Label(f, text="Save to").grid(row=r, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.outdir, width=24).grid(row=r, column=1, sticky="we")
        ttk.Button(f, text="…", width=3, command=self.pick_dir).grid(row=r, column=2)
        ttk.Checkbutton(f, text="Play after generating", variable=self.autoplay).grid(row=r + 1, columnspan=3, sticky="w", pady=4)

        gen = tk.Button(f, text="▶  Generate Song", font=("TkDefaultFont", 14, "bold"),
                        bg="#3a7d2c", fg="white", activebackground="#4c9a3a", command=self.generate, height=2)
        gen.grid(row=r + 2, columnspan=3, sticky="we", pady=(8, 4))
        b = ttk.Frame(f); b.grid(row=r + 3, columnspan=3, sticky="we")
        ttk.Button(b, text="Play last", command=self.play).pack(side="left", expand=True, fill="x")
        ttk.Button(b, text="Open folder", command=lambda: self.ensure_dir() and open_file(self.outdir.get())).pack(side="left", expand=True, fill="x")

        ttk.Label(f, text="History (double-click to play)").grid(row=r + 4, columnspan=3, sticky="w", pady=(10, 0))
        self.hist = tk.Listbox(f, height=8, width=52)
        self.hist.grid(row=r + 5, columnspan=3, sticky="we")
        self.hist.bind("<Double-Button-1>", lambda e: self.play(self.hist.get(self.hist.curselection()[0]).split("  ")[0]) if self.hist.curselection() else None)
        self.status = ttk.Label(f, text="Ready.", foreground="#555")
        self.status.grid(row=r + 6, columnspan=3, sticky="w", pady=(6, 0))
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
        tmp = os.path.join(self.outdir.get(), ".tmp.mid")
        info = generate(tmp, seed, mode, bpm, int(self.bars_v.get()), style, round(self.hum_v.get(), 2))
        path = os.path.join(self.outdir.get(), f"{info['style']}_{seed}.mid")
        os.replace(tmp, path)
        self.last = path
        desc = f"{info['style']}, {info['mode']}, {info['bpm']} bpm, seed {seed}"
        self.hist.insert(0, f"{os.path.basename(path)}  ({desc})")
        self.status.config(text=f"Saved {path}")
        if self.autoplay.get():
            self.play()

    def play(self, name=None):
        path = os.path.join(self.outdir.get(), name) if name else self.last
        if not path or not os.path.exists(path):
            messagebox.showinfo("Midimachine", "Generate a song first.")
            return
        try:
            open_file(path)
        except Exception as e:
            messagebox.showerror("Midimachine", f"Couldn't open a MIDI player:\n{e}")

def main():
    App().mainloop()

if __name__ == "__main__":
    main()
