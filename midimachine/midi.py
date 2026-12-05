"""Minimal Standard MIDI File (format 1) writer, no dependencies."""
import struct

def _vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))

class Track:
    def __init__(self, name="", channel=0, program=None):
        self.events = []  # (abs_tick, order, bytes)
        self.channel = channel
        self.program = program
        self.notes = []  # (start, dur, pitch, vel) for the built-in synth
        if name:
            b = name.encode()
            self.events.append((0, 0, b"\xff\x03" + _vlq(len(b)) + b))
        if program is not None:
            self.events.append((0, 1, bytes([0xC0 | channel, program])))

    def note(self, start, dur, pitch, vel=90):
        pitch = max(0, min(127, int(pitch)))
        self.notes.append((start, max(1, dur), pitch, max(1, min(127, int(vel)))))
        self.events.append((start, 3, bytes([0x90 | self.channel, pitch, max(1, min(127, int(vel)))])))
        self.events.append((start + max(1, dur), 2, bytes([0x80 | self.channel, pitch, 0])))

    def tempo(self, bpm):
        us = int(60_000_000 / bpm)
        self.events.append((0, 0, b"\xff\x51\x03" + us.to_bytes(3, "big")))

    def encode(self):
        data, last = b"", 0
        for t, _, ev in sorted(self.events, key=lambda e: (e[0], e[1])):
            data += _vlq(t - last) + ev
            last = t
        data += b"\x00\xff\x2f\x00"
        return b"MTrk" + struct.pack(">I", len(data)) + data

def write(path, tracks, ppq=480):
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), ppq))
        for t in tracks:
            f.write(t.encode())
