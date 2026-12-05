import argparse
from .generator import generate, MODES, STYLES, FORMS

p = argparse.ArgumentParser(description="Generate fantasy-MMO style MIDI music")
p.add_argument("-o", "--output", default="song.mid")
p.add_argument("--seed", type=int)
p.add_argument("--mode", choices=list(MODES))
p.add_argument("--style", choices=list(STYLES), help="built-in or custom style")
p.add_argument("--bpm", type=int)
p.add_argument("--bars", type=int, default=8, help="bars per section")
p.add_argument("--humanize", type=float, default=0.6, help="0 = robotic, 1 = loose")
p.add_argument("-n", "--count", type=int, default=1, help="generate N songs (seed increments)")
p.add_argument("--outdir", help="directory for batch output")
p.add_argument("--form", choices=list(FORMS), help="song structure (random if omitted)")
p.add_argument("--loop", action="store_true", help="no intro/outro, so the song loops seamlessly")
a = p.parse_args()
import os, random
if a.count == 1 and not a.outdir:
    print(generate(a.output, a.seed, a.mode, a.bpm, a.bars, a.style, a.humanize, form=a.form, loop=a.loop))
else:
    outdir = a.outdir or "."
    os.makedirs(outdir, exist_ok=True)
    base = a.seed if a.seed is not None else random.randrange(1_000_000)
    for i in range(a.count):
        seed = base + i
        info = generate(os.path.join(outdir, "tmp.mid"), seed, a.mode, a.bpm, a.bars, a.style, a.humanize, form=a.form, loop=a.loop)
        name = os.path.join(outdir, f"{info['style']}_{seed}.mid")
        os.replace(os.path.join(outdir, "tmp.mid"), name)
        print(name, info)
