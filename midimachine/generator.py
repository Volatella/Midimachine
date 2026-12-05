"""Generates short loops in the spirit of classic fantasy-MMO MIDI soundtracks:
modal melodies, General MIDI flutes/harps/strings, drone-ish bass, light percussion."""
import random
from .midi import Track, write

PPQ = 480
MODES = {
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "ionian": [0, 2, 4, 5, 7, 9, 11],
}
# GM programs (0-indexed)
PAN_FLUTE, FLUTE, HARP, STRINGS, CONTRABASS, LUTE = 75, 73, 46, 48, 43, 24

def degree_to_pitch(root, mode, deg):
    scale = MODES[mode]
    octave, idx = divmod(deg, 7)
    return root + 12 * octave + scale[idx]

def make_melody(rng, bars, beats):
    """Random walk over scale degrees, rhythmic cells, cadence on the tonic."""
    cells = [[2], [1, 1], [1.5, 0.5], [0.5, 0.5, 1], [3], [1, 0.5, 0.5]]
    notes, deg = [], 7
    for bar in range(bars):
        t = 0
        while t < beats:
            cell = rng.choice(cells)
            for d in cell:
                if t + d > beats:
                    d = beats - t
                if d <= 0:
                    break
                deg += rng.choice([-2, -1, -1, 0, 1, 1, 2, 3, -3])
                deg = max(3, min(13, deg))
                notes.append((bar * beats + t, d, deg))
                t += d
    s, _, _ = notes[-1]
    notes[-1] = (s, bars * beats - s, 7)  # end on tonic
    return notes

def develop(motif, kind, beats_per_bar, rng):
    """Motif development: repeat, sequence (transpose), inversion, retrograde rhythm."""
    if kind == "repeat":
        return list(motif)
    if kind == "sequence":
        shift = rng.choice([-2, -1, 1, 2])
        return [(s, d, deg + shift) for s, d, deg in motif]
    if kind == "inversion":
        axis = motif[0][2]
        return [(s, d, max(2, min(14, 2 * axis - deg))) for s, d, deg in motif]
    if kind == "retrograde":
        total = motif[-1][0] + motif[-1][1]
        return sorted((total - s - d, d, deg) for s, d, deg in motif)
    raise ValueError(kind)

def cadence(phrase, deg=7):
    s, _, _ = phrase[-1]
    end = max(s + d for s, d, _ in phrase)
    return phrase[:-1] + [(s, end - s, deg)]

def shift(phrase, beats):
    return [(s + beats, d, deg) for s, d, deg in phrase]

def build_form(rng, beats, bars_per_section=8):
    """Return list of (section_name, melody_notes or None, bars, intensity)."""
    half = bars_per_section // 2
    m = make_melody(rng, 2, beats)  # 2-bar core motif
    span = 2 * beats
    def phrase(kinds, final):
        out = []
        for i, k in enumerate(kinds):
            out += shift(develop(m, k, beats, rng), i * span)
        return cadence(out, final)
    A = phrase(["repeat", "sequence", "repeat", "inversion"], 7)
    B = cadence(make_melody(rng, bars_per_section, beats), 11)  # B ends on dominant
    A2 = phrase(["repeat", "sequence", "retrograde", "repeat"], 7)
    return [
        ("intro", None, 4, 0.5),
        ("A", A, bars_per_section, 0.8),
        ("B", B, bars_per_section, 1.0),
        ("A'", A2, bars_per_section, 0.9),
        ("outro", cadence(m, 7), 2, 0.6),
    ]

def generate(path, seed=None, mode=None, bpm=None, bars=8):
    """bars = bars per main section."""
    rng = random.Random(seed)
    mode = mode or rng.choice(list(MODES))
    bpm = bpm or rng.randint(80, 120)
    root = rng.choice([57, 60, 62, 55])  # A, C, D, G
    beats = 4
    q = PPQ

    cond = Track("Conductor"); cond.tempo(bpm)
    lead = Track("Lead", 0, rng.choice([PAN_FLUTE, FLUTE]))
    harp = Track("Harp", 1, rng.choice([HARP, LUTE]))
    pad = Track("Strings", 2, STRINGS)
    bass = Track("Bass", 3, CONTRABASS)
    drums = Track("Drums", 9)

    progs = {"A": rng.choice([[0, 6, 3, 4], [0, 3, 6, 4], [0, 5, 3, 4]]),
             "B": rng.choice([[3, 4, 5, 4], [5, 3, 6, 4], [3, 0, 4, 4]])}
    bar0 = 0
    for name, mel, nbars, inten in build_form(rng, beats, bars):
        base = bar0 * beats
        if mel:
            for s, d, deg in mel:
                lead.note(int((base + s) * q), int(d * q * 0.95),
                          degree_to_pitch(root, mode, deg), int(rng.randint(80, 100) * inten))
        prog = progs.get(name, progs["A"])
        for b in range(nbars):
            last = b == nbars - 1
            cd = 0 if (last and name in ("A", "A'", "outro")) else (4 if last and name == "B" else prog[b % 4])
            triad = [degree_to_pitch(root - 12, mode, cd + i) for i in (0, 2, 4)]
            start = (bar0 + b) * beats * q
            for p in triad:
                pad.note(start, beats * q, p, int(60 * inten))
            bass.note(start, 2 * q, triad[0] - 12, int(85 * inten))
            bass.note(start + 2 * q, 2 * q, triad[0] - 5, int(75 * inten))
            arp = triad + [triad[0] + 12]
            for i in range(8):
                harp.note(start + i * q // 2, q // 2, arp[[0, 1, 2, 3, 2, 1, 0, 1][i]] + 12,
                          int((60 + rng.randint(0, 15)) * inten))
            if name in ("intro", "outro"):
                continue
            for bt in range(beats):
                drums.note(start + bt * q, q // 4, 36 if bt % 2 == 0 else 39, int(75 * inten))
                if name == "B" or rng.random() < 0.4:
                    drums.note(start + bt * q + q // 2, q // 4, 54, int(55 * inten))
        bar0 += nbars

    write(path, [cond, lead, harp, pad, bass, drums], PPQ)
    return {"mode": mode, "bpm": bpm, "root": root, "seed": seed, "bars": bar0}
