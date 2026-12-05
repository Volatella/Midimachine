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
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "phrygian_dominant": [0, 1, 4, 5, 7, 8, 10],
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

def call_and_response(rng, beats, bars):
    """B section: lead 'calls' for 2 bars, counter instrument answers for 2 bars."""
    lead, counter = [], []
    for i in range(0, bars, 4):
        call = make_melody(rng, 2, beats)
        resp = develop(call, rng.choice(["sequence", "inversion", "retrograde"]), beats, rng)
        lead += shift(call, i * beats)
        counter += shift(resp, (i + 2) * beats)
    return lead, counter

FORMS = {
    "ABA":   ["intro", "A", "B", "A'", "outro"],
    "AABA":  ["intro", "A", "A2", "B", "A'", "outro"],
    "ABAC":  ["intro", "A", "B", "A'", "C", "A'", "outro"],
    "ABCA":  ["intro", "A", "B", "C", "A'", "outro"],
}

def build_form(rng, beats, bars_per_section=8, form=None, loop=False):
    """Return (form name, list of sections). Each section is a dict with
    name, melody, counter, bars, intensity, transpose (semitones)."""
    form = form or rng.choice(list(FORMS))
    m = make_melody(rng, 2, beats)  # 2-bar core motif
    span = 2 * beats
    nb = bars_per_section
    def phrase(kinds, final):
        reps = max(1, nb // 2)
        kinds = (kinds * reps)[:reps]
        out = []
        for i, k in enumerate(kinds):
            out += shift(develop(m, k, beats, rng), i * span)
        return cadence(out, final)
    lift = rng.random() < 0.35 and "outro" in FORMS[form]  # key change up a whole step for the last A'
    secs = []
    names = FORMS[form]
    if loop:
        names = [n for n in names if n not in ("intro", "outro")]
        lift = False
    last_a = max(i for i, n in enumerate(names) if n == "A'")
    for i, n in enumerate(names):
        sec = dict(name=n, melody=None, counter=[], bars=nb, intensity=0.85, transpose=0)
        if n == "intro":
            sec.update(bars=4, intensity=0.5)
        elif n == "A":
            sec.update(melody=phrase(["repeat", "sequence", "repeat", "inversion"], 7), intensity=0.8)
        elif n == "A2":
            sec.update(melody=phrase(["repeat", "inversion", "sequence", "repeat"], 7), intensity=0.85)
        elif n == "B":
            lead, counter = call_and_response(rng, beats, nb)
            sec.update(melody=cadence(lead, 11), counter=counter, intensity=1.0)
        elif n == "C":
            sec.update(melody=cadence(make_melody(rng, nb, beats), 9), intensity=0.9)
        elif n == "A'":
            mel = phrase(["repeat", "sequence", "retrograde", "repeat"], 7)
            # counter-melody: a third below the lead on longer notes
            counter = [(s0, d, deg - 2) for s0, d, deg in mel if d >= 1]
            sec.update(melody=mel, counter=counter, intensity=0.95)
            if lift and i == last_a:
                sec.update(transpose=2, intensity=1.0)
        elif n == "outro":
            sec.update(melody=cadence(m, 7), bars=2, intensity=0.6)
        secs.append(sec)
    if lift:
        for sec in secs:
            if sec["name"] == "outro":
                sec["transpose"] = 2
    return form, secs

def chord_for(name, b, nbars, progs):
    last = b == nbars - 1
    if last and name in ("A", "A2", "A'", "outro"):
        return 0
    if last and name == "B":
        return 4
    if last and name == "C":
        return 4
    return progs.get(name, progs["A"])[b % 4]

def snap_to_chord(deg, cd):
    """Move a scale degree to the nearest chord tone of the triad on degree cd."""
    tones = {(cd + k) % 7 for k in (0, 2, 4)}
    for off in (0, -1, 1, -2, 2):
        if (deg + off) % 7 in tones:
            return deg + off
    return deg

# Style presets. GM programs are 0-indexed.
# drums: (downbeat, backbeat, offbeat) GM percussion keys, or None for no drums
STYLES = {
    "town":    dict(modes=["ionian", "mixolydian"], bpm=(95, 115), lead=[PAN_FLUTE, FLUTE, 68],
                    accomp=[HARP, LUTE], pad=[STRINGS], bass=[CONTRABASS], drums=(36, 39, 54)),
    "dungeon": dict(modes=["phrygian", "aeolian"], bpm=(60, 80), lead=[71, 42, 19],
                    accomp=[HARP, 11], pad=[49, 52], bass=[CONTRABASS, 58], drums=(47, None, None)),
    "desert":  dict(modes=["phrygian_dominant", "harmonic_minor"], bpm=(90, 110), lead=[72, 104, 68],
                    accomp=[15, 107, HARP], pad=[STRINGS], bass=[CONTRABASS], drums=(60, 61, 69)),
    "shanty":  dict(modes=["dorian", "aeolian", "mixolydian"], bpm=(110, 135), lead=[21, 22, 109],
                    accomp=[25, LUTE], pad=[STRINGS], bass=[CONTRABASS, 58], drums=(36, 39, 54)),
    "elven":   dict(modes=["lydian", "ionian", "dorian"], bpm=(70, 90), lead=[FLUTE, PAN_FLUTE, 78],
                    accomp=[HARP, 8], pad=[49, 91], bass=[CONTRABASS], drums=None),
    "battle":  dict(modes=["aeolian", "dorian"], bpm=(125, 145), lead=[56, 60, 61],
                    accomp=[48, 45], pad=[48, 61], bass=[CONTRABASS, 58], drums=(36, 38, 42), busy=True),
    "castle":  dict(modes=["ionian", "mixolydian"], bpm=(85, 100), lead=[56, 60, 68],
                    accomp=[HARP, 6], pad=[STRINGS, 19], bass=[CONTRABASS, 58], drums=(47, 38, None)),
    "swamp":   dict(modes=["aeolian", "phrygian"], bpm=(65, 85), lead=[71, 70, 22],
                    accomp=[11, 25], pad=[52, 49], bass=[58, CONTRABASS], drums=(41, None, 70)),
    "snow":    dict(modes=["lydian", "aeolian"], bpm=(65, 82), lead=[FLUTE, 79, 8],
                    accomp=[HARP, 10, 8], pad=[91, 49], bass=[CONTRABASS], drums=None),
    "mining":  dict(modes=["dorian", "mixolydian"], bpm=(95, 115), lead=[71, 22, 68],
                    accomp=[25, LUTE], pad=[STRINGS], bass=[58, CONTRABASS], drums=(36, 76, 77)),
    "tavern":  dict(modes=["mixolydian", "dorian", "ionian"], bpm=(115, 135), lead=[110, 21, 109],
                    accomp=[LUTE, 25], pad=[STRINGS], bass=[CONTRABASS], drums=(36, 39, 54), busy=True),
    "boss":    dict(modes=["harmonic_minor", "phrygian"], bpm=(135, 155), lead=[61, 48, 19],
                    accomp=[48, 45], pad=[52, 48], bass=[58, CONTRABASS], drums=(36, 38, 42), busy=True),
}
BUILTIN_STYLES = set(STYLES)

# ---------------------------------------------------------------- custom styles
import json, os
CUSTOM_FILE = os.path.join(os.path.expanduser("~"), ".midimachine", "styles.json")

def load_custom_styles(path=None):
    """Add user-defined styles from the JSON file to STYLES. Returns their names."""
    path = path or CUSTOM_FILE
    try:
        data = json.load(open(path))
    except (OSError, ValueError):
        return []
    for name, st in data.items():
        if name not in BUILTIN_STYLES:
            st["bpm"] = tuple(st["bpm"])
            st["drums"] = tuple(st["drums"]) if st.get("drums") else None
            STYLES[name] = st
    return list(data)

def save_custom_style(name, style, path=None):
    """Validate and store a custom style (overwriting one of the same name)."""
    path = path or CUSTOM_FILE
    if not name or name in BUILTIN_STYLES:
        raise ValueError("Pick a new name (built-in style names are taken).")
    if not style.get("modes") or any(m not in MODES for m in style["modes"]):
        raise ValueError("Choose at least one scale.")
    lo, hi = style["bpm"]
    if not 30 <= lo <= hi <= 300:
        raise ValueError("Tempo range must be between 30 and 300, low to high.")
    for k in ("lead", "accomp", "pad", "bass"):
        if not style.get(k) or any(not 0 <= p <= 127 for p in style[k]):
            raise ValueError(f"Pick an instrument for {k}.")
    try:
        data = json.load(open(path))
    except (OSError, ValueError):
        data = {}
    data[name] = {**style, "bpm": list(style["bpm"]), "drums": list(style["drums"]) if style.get("drums") else None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, "w"), indent=2)
    STYLES[name] = {**style, "bpm": tuple(style["bpm"])}

def delete_custom_style(name, path=None):
    path = path or CUSTOM_FILE
    if name in BUILTIN_STYLES:
        raise ValueError("Built-in styles can't be deleted.")
    try:
        data = json.load(open(path))
    except (OSError, ValueError):
        data = {}
    data.pop(name, None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, "w"), indent=2)
    STYLES.pop(name, None)

# Friendly names for the instrument pickers (General MIDI programs, 0-indexed)
INSTRUMENTS = {
    "Piano": 0, "Harpsichord": 6, "Celesta": 8, "Glockenspiel": 9, "Music box": 10, "Vibraphone": 11,
    "Dulcimer": 15, "Church organ": 19, "Reed organ": 20, "Accordion": 21, "Harmonica": 22,
    "Nylon guitar": 24, "Steel guitar": 25, "Fretless bass": 35, "Cello": 42, "Contrabass": 43,
    "Pizzicato strings": 45, "Harp": 46, "Timpani": 47, "Strings": 48, "Slow strings": 49,
    "Choir": 52, "Trumpet": 56, "Tuba": 58, "French horn": 60, "Brass section": 61,
    "Oboe": 68, "Bassoon": 70, "Clarinet": 71, "Piccolo": 72, "Flute": 73, "Recorder": 74,
    "Pan flute": 75, "Whistle": 78, "Ocarina": 79, "Warm pad": 89, "Choir pad": 91,
    "Sitar": 104, "Koto": 107, "Bagpipe": 109, "Fiddle": 110, "Shanai": 111,
}
DRUM_KITS = {
    "None": None,
    "Folk (kick, clap, tambourine)": (36, 39, 54),
    "Band (kick, snare, hi-hat)": (36, 38, 42),
    "Hand drums (bongos, cabasa)": (60, 61, 69),
    "Slow toms": (47, None, None),
    "March (timpani-ish tom, snare)": (47, 38, None),
    "Woodblocks": (36, 76, 77),
}

load_custom_styles()

ARP_PATTERNS = {
    "rolling":  [0, 1, 2, 3, 2, 1, 0, 1],
    "up":       [0, 1, 2, 3, 0, 1, 2, 3],
    "alberti":  [0, 2, 1, 2, 0, 2, 1, 2],
    "strum":    None,  # lute-style block strums on beats 1 and 3
    "waltzy":   [0, 2, 3, 2, 1, 2, 3, 2],
}

def human(rng, tick, vel, amount):
    """Timing jitter (ticks) and velocity jitter; amount 0..1."""
    jt = int(rng.gauss(0, 12 * amount))
    jv = int(rng.gauss(0, 8 * amount))
    return max(0, tick + jt), max(1, min(127, vel + jv))

def ornamented_note(track, rng, start, dur, pitch, vel, scale_up, amount, q):
    """Plays a melody note, sometimes with a grace note, trill or mordent."""
    r = rng.random()
    g = q // 8
    if r < 0.12 * amount and start >= g:  # grace note from above
        track.note(start - g, g, scale_up, vel - 15)
    elif r < 0.18 * amount and dur >= 2 * q:  # trill on long notes
        t, alt = start, False
        while t < start + dur // 2:
            track.note(t, g, scale_up if alt else pitch, vel - (10 if alt else 0))
            t += g; alt = not alt
        track.note(t, start + dur - t, pitch, vel)
        return
    elif r < 0.25 * amount and dur >= q:  # mordent
        track.note(start, g, pitch, vel)
        track.note(start + g, g, scale_up, vel - 10)
        track.note(start + 2 * g, dur - 2 * g, pitch, vel)
        return
    track.note(start, dur, pitch, vel)

def generate(path, seed=None, mode=None, bpm=None, bars=8, style=None, humanize=0.6, with_tracks=False, form=None, loop=False):
    """bars = bars per main section."""
    rng = random.Random(seed)
    style = style or rng.choice(list(STYLES))
    st = STYLES[style]
    mode = mode or rng.choice(st["modes"])
    bpm = bpm or rng.randint(*st["bpm"])
    root = rng.choice([57, 60, 62, 55])  # A, C, D, G
    beats = 4
    q = PPQ

    cond = Track("Conductor"); cond.tempo(bpm)
    lead = Track("Lead", 0, rng.choice(st["lead"]))
    harp = Track("Accomp", 1, rng.choice(st["accomp"]))
    pad = Track("Pad", 2, rng.choice(st["pad"]))
    bass = Track("Bass", 3, rng.choice(st["bass"]))
    drums = Track("Drums", 9)
    counter = Track("Counter", 4, rng.choice([p for p in st["lead"] + st["accomp"] if p != lead.program] or st["lead"]))

    hz = humanize
    pat_name = "strum" if harp.program in (LUTE, 25) and rng.random() < 0.5 else \
        rng.choice([k for k in ARP_PATTERNS if k != "strum"])
    progs = {"A": rng.choice([[0, 6, 3, 4], [0, 3, 6, 4], [0, 5, 3, 4]]),
             "B": rng.choice([[3, 4, 5, 4], [5, 3, 6, 4], [3, 0, 4, 4]]),
             "C": rng.choice([[5, 2, 3, 4], [5, 3, 1, 4], [2, 5, 3, 4]])}
    progs["A2"] = progs["A'"] = progs["A"]
    form, sections = build_form(rng, beats, bars, form, loop)
    bar0 = 0
    for sec in sections:
        name, nbars, inten = sec["name"], sec["bars"], sec["intensity"]
        tonic = root + sec["transpose"]
        base = bar0 * beats
        chords = [chord_for(name, b, nbars, progs) for b in range(nbars)]
        def place(track, notes, vel_lo, vel_hi, ornaments):
            for s, d, deg in notes:
                bar_i = min(int(s // beats), nbars - 1)
                if (s % beats) in (0, 2):  # strong beats land on chord tones
                    deg = snap_to_chord(deg, chords[bar_i])
                t, v = human(rng, int((base + s) * q), int(rng.randint(vel_lo, vel_hi) * inten), hz)
                if s % (2 * beats) == 0:
                    v = min(127, v + 10)  # phrase accent
                pitch = degree_to_pitch(tonic, mode, deg)
                if ornaments:
                    ornamented_note(track, rng, t, int(d * q * 0.95), pitch, v,
                                    degree_to_pitch(tonic, mode, deg + 1), hz, q)
                else:
                    track.note(t, int(d * q * 0.95), pitch, v)
        if sec["melody"]:
            place(lead, sec["melody"], 80, 100, True)
        if sec["counter"]:
            place(counter, sec["counter"], 60, 78, False)
        for b in range(nbars):
            cd = chords[b]
            triad = [degree_to_pitch(tonic - 12, mode, cd + i) for i in (0, 2, 4)]
            start = (bar0 + b) * beats * q
            for p in triad:
                pad.note(start, beats * q, p, int(60 * inten))
            bass.note(start, 2 * q, triad[0] - 12, int(85 * inten))
            bass.note(start + 2 * q, 2 * q, triad[0] - 5, int(75 * inten))
            arp = triad + [triad[0] + 12]
            pat = ARP_PATTERNS[pat_name]
            if pat is None:
                for bt in (0, 2):
                    for k, p in enumerate(arp):  # rolled strum, slightly spread
                        t, v = human(rng, start + bt * q + k * 15, int(70 * inten), hz)
                        harp.note(t, 2 * q - k * 15, p + 12, v)
            else:
                for i in range(8):
                    t, v = human(rng, start + i * q // 2, int((60 + (10 if i % 2 == 0 else 0)) * inten), hz)
                    harp.note(t, q // 2, arp[pat[i]] + 12, v)
            if name in ("intro", "outro") or not st["drums"]:
                continue
            down, back, off = st["drums"]
            for bt in range(beats):
                hit = down if bt % 2 == 0 else back
                if hit:
                    t, v = human(rng, start + bt * q, int((80 if bt == 0 else 70) * inten), hz)
                    drums.note(t, q // 4, hit, v)
                if off and (name == "B" or st.get("busy") or rng.random() < 0.4):
                    t, v = human(rng, start + bt * q + q // 2, int(55 * inten), hz)
                    drums.note(t, q // 4, off, v)
        bar0 += nbars

    info = {"mode": mode, "bpm": bpm, "root": root, "seed": seed, "bars": bar0, "style": style, "arp": pat_name,
            "form": form, "loop": loop}
    tracks = [cond, lead, harp, pad, bass, drums, counter]
    if path:
        write(path, tracks, PPQ)
    return (info, tracks) if with_tracks else info
