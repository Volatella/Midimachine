"""Dialog for creating, editing and deleting custom styles."""
import tkinter as tk
from tkinter import ttk, messagebox
from .generator import (STYLES, MODES, BUILTIN_STYLES, INSTRUMENTS, DRUM_KITS,
                        save_custom_style, delete_custom_style)

PROG_NAMES = {v: k for k, v in INSTRUMENTS.items()}

def prog_label(p):
    return PROG_NAMES.get(p, f"Program {p}")

def label_prog(label):
    return INSTRUMENTS[label] if label in INSTRUMENTS else int(label.split()[-1])

def kit_label(drums):
    for k, v in DRUM_KITS.items():
        if (tuple(v) if v else None) == (tuple(drums) if drums else None):
            return k
    return "None"

class StyleEditor(tk.Toplevel):
    PARTS = [("lead", "Melody"), ("accomp", "Accompaniment"), ("pad", "Pad / chords"), ("bass", "Bass")]

    def __init__(self, master, start_from=None, on_saved=None):
        super().__init__(master)
        self.title("Custom style")
        self.resizable(False, False)
        self.transient(master)
        self.on_saved = on_saved
        f = ttk.Frame(self, padding=14); f.grid()
        self.name_v = tk.StringVar()
        self.base_v = tk.StringVar()
        self.lo_v, self.hi_v = tk.IntVar(value=90), tk.IntVar(value=110)
        self.kit_v = tk.StringVar(value="None")
        self.busy_v = tk.BooleanVar()
        self.part_v = {k: tk.StringVar() for k, _ in self.PARTS}

        r = 0
        ttk.Label(f, text="Start from").grid(row=r, column=0, sticky="w")
        base = ttk.Combobox(f, textvariable=self.base_v, values=list(STYLES), state="readonly", width=26)
        base.grid(row=r, column=1, columnspan=2, sticky="we", pady=2)
        base.bind("<<ComboboxSelected>>", lambda e: self.load(self.base_v.get()))
        r += 1
        ttk.Label(f, text="Name").grid(row=r, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.name_v, width=28).grid(row=r, column=1, columnspan=2, sticky="we", pady=2)
        r += 1
        ttk.Label(f, text="Scales").grid(row=r, column=0, sticky="nw")
        self.modes_lb = tk.Listbox(f, selectmode="multiple", height=len(MODES), exportselection=False, width=28)
        for m in MODES:
            self.modes_lb.insert("end", m)
        self.modes_lb.grid(row=r, column=1, columnspan=2, sticky="we", pady=2)
        r += 1
        ttk.Label(f, text="Tempo (bpm)").grid(row=r, column=0, sticky="w")
        ttk.Spinbox(f, from_=30, to=300, textvariable=self.lo_v, width=6).grid(row=r, column=1, sticky="w")
        ttk.Spinbox(f, from_=30, to=300, textvariable=self.hi_v, width=6).grid(row=r, column=2, sticky="w")
        r += 1
        names = sorted(INSTRUMENTS)
        for key, label in self.PARTS:
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w")
            ttk.Combobox(f, textvariable=self.part_v[key], values=names, state="readonly", width=26).grid(
                row=r, column=1, columnspan=2, sticky="we", pady=2)
            r += 1
        ttk.Label(f, text="Drums").grid(row=r, column=0, sticky="w")
        ttk.Combobox(f, textvariable=self.kit_v, values=list(DRUM_KITS), state="readonly", width=26).grid(
            row=r, column=1, columnspan=2, sticky="we", pady=2)
        r += 1
        ttk.Checkbutton(f, text="Busy percussion (off-beats every bar)", variable=self.busy_v).grid(
            row=r, column=1, columnspan=2, sticky="w")
        r += 1
        bf = ttk.Frame(f); bf.grid(row=r, column=0, columnspan=3, sticky="we", pady=(10, 0))
        ttk.Button(bf, text="Save style", command=self.save).pack(side="left", expand=True, fill="x")
        self.del_btn = ttk.Button(bf, text="Delete", command=self.delete)
        self.del_btn.pack(side="left", expand=True, fill="x")
        ttk.Button(bf, text="Cancel", command=self.destroy).pack(side="left", expand=True, fill="x")

        start = start_from if start_from in STYLES else "town"
        self.base_v.set(start)
        self.load(start)
        if start in BUILTIN_STYLES:
            self.name_v.set(f"my {start}")
        self.grab_set()

    def load(self, name):
        st = STYLES[name]
        if name not in BUILTIN_STYLES:
            self.name_v.set(name)
        self.modes_lb.selection_clear(0, "end")
        for i, m in enumerate(MODES):
            if m in st["modes"]:
                self.modes_lb.selection_set(i)
        self.lo_v.set(st["bpm"][0]); self.hi_v.set(st["bpm"][1])
        for key, _ in self.PARTS:
            p = st[key][0]
            if p not in PROG_NAMES:
                INSTRUMENTS[f"Program {p}"] = p
                PROG_NAMES[p] = f"Program {p}"
            self.part_v[key].set(prog_label(p))
        self.kit_v.set(kit_label(st.get("drums")))
        self.busy_v.set(bool(st.get("busy")))

    def collect(self):
        try:
            bpm = (int(self.lo_v.get()), int(self.hi_v.get()))
        except (tk.TclError, ValueError):
            raise ValueError("Tempo must be whole numbers.")
        missing = [label for key, label in self.PARTS if not self.part_v[key].get()]
        if missing:
            raise ValueError("Pick an instrument for: " + ", ".join(missing))
        return dict(
            modes=[self.modes_lb.get(i) for i in self.modes_lb.curselection()],
            bpm=bpm,
            **{key: [label_prog(self.part_v[key].get())] for key, _ in self.PARTS},
            drums=DRUM_KITS[self.kit_v.get()],
            busy=self.busy_v.get(),
        )

    def save(self):
        name = self.name_v.get().strip().lower()
        try:
            save_custom_style(name, self.collect())
        except ValueError as e:
            messagebox.showerror("Custom style", str(e), parent=self)
            return
        if self.on_saved:
            self.on_saved(name)
        self.destroy()

    def delete(self):
        name = self.name_v.get().strip().lower()
        if name not in STYLES or name in BUILTIN_STYLES:
            messagebox.showinfo("Custom style", "Only saved custom styles can be deleted.", parent=self)
            return
        if messagebox.askyesno("Custom style", f"Delete the style '{name}'?", parent=self):
            delete_custom_style(name)
            if self.on_saved:
                self.on_saved(None)
            self.destroy()
