"""Plays a WAV file with whatever the OS provides; no third-party packages."""
import shutil, subprocess, sys

class Player:
    def __init__(self):
        self.proc = None

    def play(self, wav):
        self.stop()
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
