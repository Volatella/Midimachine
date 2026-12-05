"""Plays a WAV file with whatever the OS provides; no third-party packages.
Seeking works by writing a trimmed copy of the WAV and playing that."""
import os, shutil, subprocess, sys, tempfile, wave

class Player:
    def __init__(self):
        self.proc = None
        self._flip = 0

    def _trim(self, wav, offset):
        with wave.open(wav, "rb") as src:
            rate = src.getframerate()
            src.setpos(min(src.getnframes(), int(offset * rate)))
            frames = src.readframes(src.getnframes())
            params = src.getparams()
        # alternate between two files so we never overwrite the one still being played
        self._flip ^= 1
        tmp = os.path.join(tempfile.gettempdir(), f"midimachine_seek_{os.getpid()}_{self._flip}.wav")
        with wave.open(tmp, "wb") as dst:
            dst.setparams(params)
            dst.writeframes(frames)
        return tmp

    def play(self, wav, offset=0.0):
        self.stop()
        if offset > 0.05:
            wav = self._trim(wav, offset)
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return
        if sys.platform == "darwin":
            cmd = ["afplay", wav]
        else:
            for c in (["paplay"], ["pw-play"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
                if shutil.which(c[0]):
                    cmd = c + [wav]
                    break
            else:
                raise RuntimeError("No audio player found (install pulseaudio-utils or alsa-utils).")
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc = None
