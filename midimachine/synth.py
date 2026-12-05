"""Tiny pure-Python software synth: renders generated tracks to a WAV file.
Uses numpy for speed if installed, but works without it."""
import math, random, struct, wave
from array import array

SR = 22050
_cache = {}

def _family(program, channel):
    if channel == 9:
        return "drums"
    if program is None:
        return "pluck"
    if program in (24, 25, 46, 15, 107, 105, 8, 11):  # guitars, harp, dulcimer, koto, celesta, vibes
        return "pluck"
    if 32 <= program <= 43 or program in (58,):        # basses, contrabass, tuba
        return "bass"
    if 40 <= program <= 55 or 88 <= program <= 95 or program in (19, 49, 52, 61, 91):
        return "pad"
    if 56 <= program <= 63:
        return "brass"
    if program in (21, 22, 109, 68, 71, 72, 104):      # accordion, harmonica, bagpipe, reeds, shanai
        return "reed"
    return "flute"

def _freq(p):
    return 440.0 * 2 ** ((p - 69) / 12)

def _tone(fam, pitch, n):
    """Return a list of n float samples (-1..1) for one note."""
    key = (fam, pitch, n)
    if key in _cache:
        return _cache[key]
    f = _freq(pitch)
    out = [0.0] * n
    if fam == "pluck":  # Karplus-Strong string
        period = max(2, int(SR / f))
        rnd = random.Random(pitch)
        buf = [rnd.uniform(-1, 1) for _ in range(period)]
        for i in range(n):
            j = i % period
            v = buf[j]
            out[i] = v
            buf[j] = 0.497 * (v + buf[(j + 1) % period])
    else:
        harm = {"flute": [(1, 1.0), (2, 0.15), (3, 0.05)],
                "reed": [(1, 1.0), (2, 0.5), (3, 0.35), (4, 0.2), (5, 0.12)],
                "brass": [(1, 1.0), (2, 0.7), (3, 0.5), (4, 0.3), (5, 0.2), (6, 0.1)],
                "pad": [(1, 1.0), (2, 0.4), (3, 0.25), (4, 0.15)],
                "bass": [(1, 1.0), (2, 0.35), (3, 0.1)]}[fam]
        harm = [(h, a) for h, a in harm if f * h < SR / 2]
        norm = sum(a for _, a in harm)
        att = {"flute": 0.04, "reed": 0.02, "brass": 0.03, "pad": 0.25, "bass": 0.01}[fam] * SR
        rel = min(n // 3, int(0.06 * SR))
        vib = 5.0 if fam in ("flute", "reed", "pad") else 0.0
        w = 2 * math.pi * f / SR
        ph = 0.0
        for i in range(n):
            ph += w * (1 + 0.004 * math.sin(2 * math.pi * vib * i / SR) * min(1, i / SR * 3))
            s = 0.0
            for h, a in harm:
                s += a * math.sin(h * ph)
            env = min(1.0, i / att) if att else 1.0
            if fam == "bass":
                env *= math.exp(-i / SR * 1.5)
            if i > n - rel:
                env *= (n - i) / rel
            out[i] = s / norm * env
    _cache[key] = out
    return out

def _drum(pitch, n):
    key = ("drum", pitch, n)
    if key in _cache:
        return _cache[key]
    rnd = random.Random(pitch)
    out = [0.0] * n
    if pitch in (35, 36, 41, 43, 45, 47, 48, 50, 60, 61, 64):  # kicks, toms, bongos, congas
        f0 = {35: 55, 36: 60}.get(pitch, 90 + (pitch - 40) * 12)
        ph = 0.0
        for i in range(n):
            t = i / SR
            ph += 2 * math.pi * f0 * (1 + 2 * math.exp(-t * 40)) / SR
            out[i] = math.sin(ph) * math.exp(-t * 14)
    else:  # snare, clap, hats, tambourine, shakers: filtered noise
        decay = {42: 60, 54: 25, 69: 35, 70: 35}.get(pitch, 22)
        prev = 0.0
        for i in range(n):
            x = rnd.uniform(-1, 1)
            hp = x - prev; prev = x
            out[i] = (hp * 0.6 if pitch in (42, 54, 69, 70) else x * 0.7) * math.exp(-i / SR * decay)
    _cache[key] = out
    return out

def render(tracks, bpm, path, ppq=480):
    """Mix all notes from the tracks into a 16-bit mono WAV. Returns duration in seconds."""
    spt = 60.0 / bpm / ppq  # seconds per tick
    end = max((s + d for t in tracks for s, d, _, _ in t.notes), default=0)
    total = int((end * spt + 1.5) * SR)
    mix = [0.0] * total
    gains = {"drums": 0.5, "pluck": 0.45, "pad": 0.12, "bass": 0.4, "flute": 0.35,
             "reed": 0.3, "brass": 0.3}
    for t in tracks:
        fam = _family(t.program, t.channel)
        for s, d, p, v in t.notes:
            if fam == "drums":
                n = int(0.35 * SR); wav = _drum(p, n)
            else:
                ring = 0.6 if fam == "pluck" else 0.05
                n = int((d * spt + ring) * SR); wav = _tone(fam, p, n)
            g = gains[fam] * (v / 127) ** 1.5
            i0 = int(s * spt * SR)
            m = min(n, total - i0)
            for i in range(m):
                mix[i0 + i] += wav[i] * g
    peak = max(1e-9, max(abs(x) for x in mix))
    scale = 32000 / max(peak, 1.0)
    pcm = array("h", (int(x * scale) for x in mix))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return total / SR
