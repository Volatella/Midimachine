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

def generate(path, seed=None, mode=None, bpm=None, bars=16):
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

    half = bars // 2
    motif = make_melody(rng, half, beats)
    answer = make_melody(rng, half, beats)
    for s, d, deg in motif + [(s + half * beats, d, deg) for s, d, deg in answer]:
        lead.note(int(s * q), int(d * q * 0.95), degree_to_pitch(root, mode, deg), rng.randint(80, 100))

    prog = rng.choice([[0, 6, 3, 4], [0, 3, 6, 4], [0, 5, 3, 4], [0, 6, 5, 4]])
    for bar in range(bars):
        chord_deg = prog[bar % 4] if bar != bars - 1 else 0
        triad = [degree_to_pitch(root - 12, mode, chord_deg + i) for i in (0, 2, 4)]
        start = bar * beats * q
        for p in triad:
            pad.note(start, beats * q, p, 55)
        bass.note(start, 2 * q, triad[0] - 12, 85)
        bass.note(start + 2 * q, 2 * q, triad[0] - 12 + 7, 75)
        arp = triad + [triad[0] + 12]
        for i in range(8):
            harp.note(start + i * q // 2, q // 2, arp[[0, 1, 2, 3, 2, 1, 0, 1][i]] + 12, 60 + rng.randint(0, 15))
        for b in range(beats):
            drums.note(start + b * q, q // 4, 36 if b % 2 == 0 else 39, 70)  # bass drum / hand clap
            if rng.random() < 0.5:
                drums.note(start + b * q + q // 2, q // 4, 54, 50)  # tambourine

    write(path, [cond, lead, harp, pad, bass, drums], PPQ)
    return {"mode": mode, "bpm": bpm, "root": root, "seed": seed}
