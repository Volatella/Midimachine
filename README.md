# Midimachine

Generates MIDI music in the style of classic RuneScape-era soundtracks (modal flute melodies, harp arpeggios, strings, simple percussion). No dependencies.

    python3 -m midimachine -o song.mid --seed 42 --mode dorian

Styles: `--style town|dungeon|desert|shanty|elven|battle` (random if omitted).

Humanization (timing/velocity jitter, grace notes, trills, mordents): `--humanize 0..1` (default 0.6).
