"""Regression tests for hv.py and record_web.mjs. Standard library only.

Run from the repo root:  python3 -m unittest discover -s skills/demoreel/tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
HV = os.path.join(SCRIPTS, "hv.py")
HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def hv(*args, cwd=None):
    return subprocess.run([sys.executable, HV] + list(args), cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + list(args), check=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.proj = os.path.join(self.tmp, "proj")
        r = hv("init", self.proj, "--name", "Demo")
        self.assertEqual(r.returncode, 0, r.stderr)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def set_video(self, **kw):
        v = self.video()
        v.update(kw)
        with open(os.path.join(self.proj, "video.json"), "w") as f:
            json.dump(v, f, indent=2)

    def video(self):
        with open(os.path.join(self.proj, "video.json")) as f:
            return json.load(f)


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
class MusicStartAuto(Base):
    def setUp(self):
        super().setUp()
        ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=60", "-t", "2", "-pix_fmt", "yuv420p",
               os.path.join(self.proj, "clips", "demo1.mp4"))
        os.makedirs(os.path.join(self.proj, "music"))
        ffmpeg("-f", "lavfi", "-i", "aevalsrc=if(lt(t\\,10)\\,0.03\\,0.5)*sin(2*PI*440*t):s=44100:d=70",
               os.path.join(self.proj, "music", "track.wav"))
        self.set_video(music="music/track.wav",
                       beats=[{"id": "demo1", "kind": "clip", "src": "clips/demo1.mp4", "frame": "full", "dur": 1}])

    def build_ok(self):
        r = hv("build", self.proj)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.proj, "out", "demo_v1.mp4")))
        return r

    def test_auto_builds(self):
        self.assertEqual(self.video()["music_start"], "auto")
        r = self.build_ok()
        self.assertIn("starting the track at", r.stdout)

    def test_number_still_builds(self):
        self.set_video(music_start=0)
        self.build_ok()


if __name__ == "__main__":
    unittest.main()
