import argparse
from .generator import generate, MODES, STYLES

p = argparse.ArgumentParser(description="Generate fantasy-MMO style MIDI music")
p.add_argument("-o", "--output", default="song.mid")
p.add_argument("--seed", type=int)
p.add_argument("--mode", choices=list(MODES))
p.add_argument("--style", choices=list(STYLES))
p.add_argument("--bpm", type=int)
p.add_argument("--bars", type=int, default=8, help="bars per section")
p.add_argument("--humanize", type=float, default=0.6, help="0 = robotic, 1 = loose")
a = p.parse_args()
print(generate(a.output, a.seed, a.mode, a.bpm, a.bars, a.style, a.humanize))
