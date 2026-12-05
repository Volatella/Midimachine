"""Pure-Python software synth: renders generated tracks to a stereo WAV file.

Instruments are wavetable oscillators (band-limited per pitch), Karplus-Strong
plucked strings, and noise/pitch-swept drums. A Schroeder reverb and a soft
limiter finish the mix. No third-party packages."""
import math, random, wave
from array import array

SR = 22050
TABLE = 2048
_cache = {}
_tables = {}

# ---------------------------------------------------------------- instruments
def _family(program, channel):
    if channel == 9:
        return "drums"
    if program is None:
        return "pluck"
    if program in (0, 6, 8, 9, 10, 11, 15, 24, 25, 45, 46, 47, 104, 105, 107):  # piano, harpsichord, bells, guitars, harp, timpani, sitar, koto
        return "pluck"
    if 32 <= program <= 43 or program == 58:                 # basses, contrabass, tuba
        return "bass"
    if program in (19, 20):                                  # organs
        return "organ"
    if 40 <= program <= 55 or 88 <= program <= 95 or program in (49, 52, 91):
        return "strings"
    if 56 <= program <= 63:
        return "brass"
    if program in (71,):                                     # clarinet: odd harmonics
        return "clarinet"
    if program == 110:                                       # fiddle
        return "strings"
    if program in (21, 22, 68, 70, 109, 111):                # accordion, harmonica, oboe, bassoon, bagpipe, shanai
        return "reed"
    return "flute"

# harmonic recipes: list of (harmonic number, amplitude)
RECIPES = {
    "flute":    [(1, 1.0), (2, 0.22), (3, 0.08), (4, 0.03)],
    "reed":     [(n, 1.0 / n ** 0.8) for n in range(1, 16)],
    "clarinet": [(n, 1.0 / n) for n in range(1, 20, 2)],
    "brass":    [(n, 1.0 / n ** 0.7) for n in range(1, 20)],
    "strings":  [(n, 1.0 / n) for n in range(1, 24)],   # sawtooth
    "organ":    [(1, 1.0), (2, 0.6), (3, 0.3), (4, 0.4), (6, 0.2), (8, 0.25)],
    "bass":     [(1, 1.0), (2, 0.45), (3, 0.2), (4, 0.1), (5, 0.05)],
}

# per family: attack s, decay s, sustain level, release s, vibrato depth (ratio), detuned voices
ENV = {
    "flute":    (0.05, 0.10, 0.85, 0.08, 0.005, 1),
    "reed":     (0.03, 0.10, 0.80, 0.06, 0.004, 1),
    "clarinet": (0.03, 0.10, 0.85, 0.06, 0.002, 1),
    "brass":    (0.04, 0.15, 0.75, 0.08, 0.003, 2),
    "strings":  (0.30, 0.20, 0.90, 0.30, 0.004, 3),
    "organ":    (0.01, 0.05, 1.00, 0.05, 0.000, 2),
    "bass":     (0.008, 0.40, 0.45, 0.06, 0.000, 1),
}

def _table(fam, pitch):
    """One cycle of a band-limited wave for this family at this pitch."""
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    maxh = max(1, int((SR / 2) / f))
    harm = [(h, a) for h, a in RECIPES[fam] if h <= maxh]
    key = (fam, tuple(h for h, _ in harm))
    if key not in _tables:
        norm = sum(a for _, a in harm)
        _tables[key] = [sum(a * math.sin(2 * math.pi * h * i / TABLE) for h, a in harm) / norm
                        for i in range(TABLE)]
    return _tables[key]

def _env(fam, n, i_len):
    a, d, s, r, _, _ = ENV[fam]
    a, d, r = int(a * SR) or 1, int(d * SR) or 1, int(r * SR) or 1
    hold = max(1, i_len)
    out = [0.0] * n
    for i in range(n):
        if i < a:
            e = i / a
        elif i < a + d:
            e = 1 - (1 - s) * (i - a) / d
        else:
            e = s
        if i >= hold:
            e *= max(0.0, 1 - (i - hold) / r)
        out[i] = e
    return out

def _tone(fam, pitch, n, held):
    key = (fam, pitch, n, held)
    if key in _cache:
        return _cache[key]
    tab = _table(fam, pitch)
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    _, _, _, _, vib, voices = ENV[fam]
    env = _env(fam, n, held)
    out = [0.0] * n
    detunes = [0.0] if voices == 1 else [(-1 + 2 * k / (voices - 1)) * 0.006 for k in range(voices)]
    rnd = random.Random(pitch)
    for dt in detunes:
        inc = f * (1 + dt) * TABLE / SR
        ph = rnd.random() * TABLE
        vrate = 2 * math.pi * (5.0 + rnd.random()) / SR
        for i in range(n):
            # vibrato fades in after ~0.25 s
            m = 1 + vib * math.sin(vrate * i) * min(1.0, i / (0.25 * SR)) if vib else 1
            ph = (ph + inc * m) % TABLE
            out[i] += tab[int(ph)]
    gain = 1 / len(detunes)
    if fam == "flute":  # breath noise at the attack
        att = int(0.08 * SR)
        prev = 0.0
        for i in range(min(n, att)):
            x = rnd.uniform(-1, 1); prev += 0.3 * (x - prev)
            out[i] += prev * 0.5 * (1 - i / att)
    if fam == "brass":  # brightness swell: lowpass that opens with the attack
        y = 0.0
        for i in range(n):
            k = 0.15 + 0.85 * min(1.0, i / (0.12 * SR))
            y += k * (out[i] - y); out[i] = y
    for i in range(n):
        out[i] *= env[i] * gain
    _cache[key] = out
    return out

def _pluck(pitch, n):
    key = ("pluck", pitch, n)
    if key in _cache:
        return _cache[key]
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    period = max(2, int(SR / f))
    rnd = random.Random(pitch)
    # pre-filtered noise burst gives a softer, harp-like attack
    buf, prev = [], 0.0
    for _ in range(period):
        prev += 0.5 * (rnd.uniform(-1, 1) - prev); buf.append(prev)
    damp = 0.4985 if pitch < 72 else 0.4965
    out = [0.0] * n
    for i in range(n):
        j = i % period
        v = buf[j]
        out[i] = v
        buf[j] = damp * (v + buf[(j + 1) % period])
    fade = min(n, int(0.02 * SR))
    for i in range(fade):
        out[n - 1 - i] *= i / fade
    _cache[key] = out
    return out

KICKS = (35, 36)
TOMS = (41, 43, 45, 47, 48, 50)
HAND = (60, 61, 62, 63, 64)            # bongos, congas
SNARES = (38, 40, 39)                   # snare, electric snare, clap
METAL = (42, 44, 46, 51, 54, 69, 70)    # hats, ride, tambourine, cabasa, maracas

def _drum(pitch, n):
    key = ("drum", pitch, n)
    if key in _cache:
        return _cache[key]
    rnd = random.Random(pitch)
    out = [0.0] * n
    if pitch in (76, 77):  # wood blocks: short pitched knock
        f0 = 900 if pitch == 76 else 650
        for i in range(n):
            t = i / SR
            out[i] = math.sin(2 * math.pi * f0 * t) * math.exp(-t * 60) * 0.8
    elif pitch in KICKS or pitch in TOMS or pitch in HAND:
        if pitch in KICKS:
            f0, sweep, dec = 52, 3.0, 9
        elif pitch in TOMS:
            f0, sweep, dec = 80 + (pitch - 41) * 14, 1.0, 10
        else:
            f0, sweep, dec = 200 + (64 - pitch) * 40, 0.5, 22
        ph = 0.0
        for i in range(n):
            t = i / SR
            ph += 2 * math.pi * f0 * (1 + sweep * math.exp(-t * 35)) / SR
            out[i] = math.sin(ph) * math.exp(-t * dec)
        for i in range(min(n, 60)):  # click
            out[i] += rnd.uniform(-1, 1) * 0.3 * (1 - i / 60)
    elif pitch in SNARES:
        ph, prev = 0.0, 0.0
        clap = pitch == 39
        for i in range(n):
            t = i / SR
            x = rnd.uniform(-1, 1); hp = x - prev; prev = x
            noise = hp * math.exp(-t * (25 if not clap else 30))
            if clap:  # three quick bursts
                noise *= 1.0 if (t > 0.02 or int(t * 300) % 2 == 0) else 0.3
                out[i] = noise * 0.8
            else:
                ph += 2 * math.pi * 185 / SR
                out[i] = noise * 0.7 + math.sin(ph) * math.exp(-t * 30) * 0.5
    else:  # metallic: high-passed noise, short decay
        dec = {42: 70, 44: 60, 46: 12, 51: 8, 54: 22, 69: 40, 70: 35}.get(pitch, 40)
        p1 = p2 = 0.0
        for i in range(n):
            x = rnd.uniform(-1, 1)
            hp = x - 2 * p1 + p2; p2 = p1; p1 = x  # 2nd-order difference = brighter
            out[i] = hp * 0.3 * math.exp(-i / SR * dec)
    _cache[key] = out
    return out

# ---------------------------------------------------------------- mixing
PAN = {"Lead": 0.0, "Accomp": -0.35, "Pad": 0.3, "Bass": 0.0, "Drums": 0.0, "Counter": 0.4}
DRUM_PAN = {42: 0.3, 44: 0.3, 46: 0.3, 54: -0.3, 69: 0.4, 70: -0.4, 60: -0.25, 61: 0.25, 39: 0.1}
GAIN = {"drums": 0.55, "pluck": 0.5, "strings": 0.16, "organ": 0.12, "bass": 0.55,
        "flute": 0.38, "reed": 0.22, "clarinet": 0.3, "brass": 0.26}
SEND = {"drums": 0.12, "pluck": 0.35, "strings": 0.45, "organ": 0.4, "bass": 0.05,
        "flute": 0.35, "reed": 0.3, "clarinet": 0.35, "brass": 0.3}

def _comb(x, delay, fb, damp):
    y = [0.0] * len(x)
    buf = [0.0] * delay
    lp = 0.0
    j = 0
    for i, v in enumerate(x):
        out = buf[j]
        lp = out * (1 - damp) + lp * damp
        buf[j] = v + lp * fb
        y[i] = out
        j += 1
        if j == delay:
            j = 0
    return y

def _allpass(x, delay, g=0.5):
    buf = [0.0] * delay
    y = [0.0] * len(x)
    j = 0
    for i, v in enumerate(x):
        b = buf[j]
        out = -v + b
        buf[j] = v + b * g
        y[i] = out
        j += 1
        if j == delay:
            j = 0
    return y

def reverb(x, size=1.0):
    """Schroeder/Freeverb-style mono reverb; returns (left, right)."""
    sc = SR / 44100
    combs_l = [1116, 1188, 1277, 1356]
    combs_r = [d + 23 for d in combs_l]
    out = []
    for combs in (combs_l, combs_r):
        acc = [0.0] * len(x)
        for d in combs:
            c = _comb(x, int(d * sc), 0.80 * size, 0.25)
            for i, v in enumerate(c):
                acc[i] += v
        for d in (556, 441):
            acc = _allpass(acc, int(d * sc))
        out.append(acc)
    return out

def render(tracks, bpm, path, ppq=480, reverb_amount=1.0):
    """Mix all notes into a 16-bit stereo WAV. Returns duration in seconds."""
    spt = 60.0 / bpm / ppq
    end = max((s + d for t in tracks for s, d, _, _ in t.notes), default=0)
    total = int((end * spt + 2.5) * SR)
    L, R, send = [0.0] * total, [0.0] * total, [0.0] * total
    for t in tracks:
        fam = _family(t.program, t.channel)
        name = next((ev[3:].decode(errors="ignore") for _, _, ev in t.events if ev[:2] == b"\xff\x03"), "")
        name = name[1:] if name and ord(name[0]) < 32 else name
        for s, d, p, v in t.notes:
            held = int(d * spt * SR)
            if fam == "drums":
                wav = _drum(p, int((0.8 if p in (46, 51) else 0.45) * SR))
                pan = DRUM_PAN.get(p, 0.0)
            elif fam == "pluck":
                wav = _pluck(p, held + int(0.9 * SR))
                pan = PAN.get(name, 0.0)
            else:
                rel = int(ENV[fam][3] * SR)
                wav = _tone(fam, p, held + rel, held)
                pan = PAN.get(name, 0.0)
            g = GAIN[fam] * (v / 127) ** 1.6
            gl, gr = g * math.cos((pan + 1) * math.pi / 4), g * math.sin((pan + 1) * math.pi / 4)
            sg = g * SEND[fam]
            i0 = int(s * spt * SR)
            m = min(len(wav), total - i0)
            for i in range(m):
                w = wav[i]
                k = i0 + i
                L[k] += w * gl; R[k] += w * gr; send[k] += w * sg
    if reverb_amount > 0:
        rl, rr = reverb(send)
        wet = 0.22 * reverb_amount
        for i in range(total):
            L[i] += rl[i] * wet; R[i] += rr[i] * wet
    peak = max(1e-9, max(max(abs(x) for x in L), max(abs(x) for x in R)))
    drive = 1.3 / peak  # normalise, then soft-clip with tanh for gentle limiting
    norm = 30000 / math.tanh(1.3)
    pcm = array("h", [0]) * (2 * total)
    th = math.tanh
    for i in range(total):
        pcm[2 * i] = int(th(L[i] * drive) * norm)
        pcm[2 * i + 1] = int(th(R[i] * drive) * norm)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return total / SR
