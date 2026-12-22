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


class BeatId(Base):
    def test_unsafe_ids_rejected(self):
        victim = os.path.join(self.tmp, "victim.mp4")
        with open(victim, "w") as f:
            f.write("original")
        for bid in ("../victim", "../../victim", "a/b", "a\\b", os.path.join(self.tmp, "abs"), "C:x", "..", ".", "", None, 7):
            beat = {"kind": "title", "dur": 2, "text": "Hello"}
            if bid is not None:
                beat["id"] = bid
            self.set_video(beats=[beat])
            r = hv("build", self.proj, "--no-music")
            self.assertNotEqual(r.returncode, 0, bid)
            self.assertIn("is not a plain name", r.stderr, bid)
        with open(victim) as f:
            self.assertEqual(f.read(), "original")
        self.assertFalse(os.path.exists(os.path.join(self.proj, "seg")))
        self.assertFalse(os.path.exists(os.path.join(self.proj, "hf")))

    def test_segment_symlink_out_of_project_refused(self):
        victim = os.path.join(self.tmp, "victim.mp4")
        with open(victim, "w") as f:
            f.write("original")
        os.makedirs(os.path.join(self.proj, "seg"))
        try:
            os.symlink(victim, os.path.join(self.proj, "seg", "hook.mp4"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        self.set_video(beats=[{"id": "hook", "kind": "title", "dur": 2, "text": "Hello"}])
        r = hv("build", self.proj, "--no-music")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("would write outside", r.stderr)
        with open(victim) as f:
            self.assertEqual(f.read(), "original")

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
    def test_plain_id_builds(self):
        ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=60", "-t", "2", "-pix_fmt", "yuv420p",
               os.path.join(self.proj, "clips", "demo1.mp4"))
        self.set_video(beats=[{"id": "demo-1.v2_b", "kind": "clip", "src": "clips/demo1.mp4", "frame": "full", "dur": 1}])
        r = hv("build", self.proj, "--no-music")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.proj, "seg", "demo-1.v2_b.mp4")))


class WebrecName(Base):
    def test_unsafe_names_rejected(self):
        steps = os.path.join(self.proj, "rec", "s.steps.json")
        with open(steps, "w") as f:
            f.write("[]")
        for name in ("../../escaped", "../x", "a/b", "a\\b", "/tmp/x", "..", ".", ""):
            r = hv("webrec", self.proj, "--name", name, "--url", "about:blank", "--steps", steps)
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn("--name must be a plain file name", r.stderr, name)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escaped.mp4")))


@unittest.skipUnless(shutil.which("node"), "needs node")
class RecordWebOutput(unittest.TestCase):
    def test_refuses_output_without_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            victim = os.path.join(tmp, "victim")
            os.makedirs(victim)
            marker = os.path.join(victim, "marker.txt")
            with open(marker, "w") as f:
                f.write("keep")
            for out in (victim, victim + "/", os.path.join(tmp, "x.mov")):
                # deps points nowhere: the output check has to fail before puppeteer is even loaded
                r = subprocess.run(["node", os.path.join(SCRIPTS, "record_web.mjs"), os.path.join(tmp, "nodeps"),
                                    "about:blank", os.path.join(tmp, "none.json"), out],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self.assertNotEqual(r.returncode, 0, out)
                self.assertIn("Output must be a file path ending in .mp4", r.stderr, out)
            self.assertTrue(os.path.exists(marker))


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
