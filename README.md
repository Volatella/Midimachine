# Midimachine

Generates MIDI music in the style of classic early-2000s fantasy MMO soundtracks (RuneScape-era):
modal flute melodies, harp/lute accompaniment, string pads, drone-ish bass and light percussion.
Pure Python 3, no dependencies.

## One-click start (GUI)

Double-click the launcher for your system (needs Python 3 with Tkinter, which the python.org installers include):

- **Windows:** `start.bat`
- **macOS:** `start.command`
- **Linux:** `start.sh` (on Debian/Ubuntu, `sudo apt install python3-tk` if Tkinter is missing)

Pick a style (or leave it random) and press **Generate Song**. Songs are saved to `~/Midimachine Songs` (change it under **File > Change save folder…**; the path is kept off the main window)
and play right inside the app (built-in stereo synthesizer with reverb, nothing to install). Double-click a history entry to replay it.

The app shows each song as a colour-coded piano roll with a moving playhead. Click anywhere on it (or drag the slider) to jump there. **Play/Pause**, **Stop** and **Repeat** control playback, **★ Favourite** copies the song into a `Favourites` folder, and **File → Export WAV… / Save MIDI as…** saves the current song wherever you like. Shortcuts: Enter = generate, Space = play/pause.

## Command line

```bash
python3 -m midimachine -o song.mid
python3 -m midimachine -o dungeon.mid --style dungeon --seed 7
python3 -m midimachine -n 10 --outdir songs --style town
```

| Option | Meaning |
|---|---|
| `-o, --output` | output file (single song), default `song.mid` |
| `--style` | `town`, `dungeon`, `desert`, `shanty`, `elven`, `battle`, `castle`, `swamp`, `snow`, `mining`, `tavern`, `boss`, or a custom style (random if omitted) |
| `--mode` | scale: `ionian`, `dorian`, `phrygian`, `lydian`, `mixolydian`, `aeolian`, `harmonic_minor`, `phrygian_dominant` |
| `--bpm` | tempo (defaults to the style's range) |
| `--bars` | bars per main section (default 8) |
| `--form` | song structure: `ABA`, `AABA`, `ABAC`, `ABCA` (random if omitted) |
| `--loop` | leave out the intro and outro so the song loops seamlessly |
| `--humanize` | 0 = strictly on the beat, 1 = loosest timing and most ornaments (default 0.6) |
| `--seed` | same seed + same options = same song |
| `-n, --count`, `--outdir` | batch: writes `<style>_<seed>.mid` files, seeds counting up from `--seed` |

## How it works

- **Form:** intro, then one of ABA, AABA, ABAC or ABCA, then outro. A and A' develop a 2-bar motif (repeat, sequence, inversion, retrograde); B contrasts and ends on the dominant.
- **Harmony:** diatonic progressions per section, cadences to the tonic; melody notes on strong beats land on chord tones.
- **Texture:** in B the lead and a second instrument trade 2-bar phrases (call and response); in A' the second instrument plays a counter-melody a third below. Some songs lift the key up a whole step for the last A'.
- **Styles:** each preset sets scales, tempo range, General MIDI instruments and drum kit.
- **Feel:** timing and velocity jitter, phrase accents, grace notes, trills, mordents, and arpeggio or strum accompaniment patterns.

## Tests

```bash
python3 -m unittest discover tests
```

## Windows exe

Every push builds `Midimachine.exe` on GitHub Actions (workflow "Build Windows exe"); download it from the run's artifacts.

## Custom styles

In the app, **Styles → New custom style…** (or **Edit / copy selected style…**) lets you pick scales, a tempo range, the instrument for each part and a drum kit. Custom styles are saved to `~/.midimachine/styles.json` and also work on the command line with `--style <name>`.
