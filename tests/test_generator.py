import os, tempfile, unittest
from midimachine import generate
from midimachine.generator import STYLES, MODES, develop
from midimachine.midi import _vlq
import random

class T(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def path(self, n):
        return os.path.join(self.dir, n)

    def test_vlq(self):
        self.assertEqual(_vlq(0), b"\x00")
        self.assertEqual(_vlq(0x7F), b"\x7f")
        self.assertEqual(_vlq(0x80), b"\x81\x00")
        self.assertEqual(_vlq(0x0FFFFFFF), b"\xff\xff\xff\x7f")

    def test_valid_header_all_styles(self):
        for st in STYLES:
            p = self.path(st + ".mid")
            info = generate(p, seed=1, style=st)
            data = open(p, "rb").read()
            self.assertTrue(data.startswith(b"MThd"))
            self.assertEqual(data.count(b"MTrk"), 6)
            self.assertEqual(info["style"], st)
            self.assertIn(info["mode"], MODES)

    def test_seed_reproducible(self):
        a, b, c = self.path("a"), self.path("b"), self.path("c")
        generate(a, seed=42); generate(b, seed=42); generate(c, seed=43)
        self.assertEqual(open(a, "rb").read(), open(b, "rb").read())
        self.assertNotEqual(open(a, "rb").read(), open(c, "rb").read())

    def test_track_lengths_match_chunks(self):
        p = self.path("x.mid"); generate(p, seed=7)
        d = open(p, "rb").read(); i = 14
        while i < len(d):
            self.assertEqual(d[i:i+4], b"MTrk")
            n = int.from_bytes(d[i+4:i+8], "big")
            self.assertTrue(d[i+8:i+8+n].endswith(b"\xff\x2f\x00"))
            i += 8 + n
        self.assertEqual(i, len(d))

    def test_develop_preserves_length(self):
        rng = random.Random(0)
        m = [(0, 1, 7), (1, 1, 8), (2, 2, 9)]
        for k in ("repeat", "sequence", "inversion", "retrograde"):
            self.assertEqual(len(develop(m, k, 4, rng)), 3)

if __name__ == "__main__":
    unittest.main()
