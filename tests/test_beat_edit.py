import array
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from beat_edit.audio import SAMPLE_RATE, analyze, estimate_bpm, onset_envelope
from beat_edit.plan import make_plan
from beat_edit.render import render

HAS_FFMPEG = shutil.which("ffmpeg") is not None


def click_track(bpm: float, seconds: float) -> array.array:
    """Áudio sintético: um clique curto em cada batida."""
    samples = array.array("f", [0.0]) * int(SAMPLE_RATE * seconds)
    period = 60.0 / bpm
    t = 0.0
    while t < seconds:
        start = int(t * SAMPLE_RATE)
        for i in range(2000):
            if start + i < len(samples):
                samples[start + i] = math.sin(i / 10.0) * (1 - i / 2000)
        t += period
    return samples


class TestAudio(unittest.TestCase):
    def test_bpm_120(self):
        env = onset_envelope(click_track(120, 10))
        self.assertAlmostEqual(estimate_bpm(env), 120, delta=3)

    def test_bpm_156(self):
        env = onset_envelope(click_track(156, 10))
        self.assertAlmostEqual(estimate_bpm(env), 156, delta=4)

    def test_bpm_90(self):
        env = onset_envelope(click_track(90, 12))
        self.assertAlmostEqual(estimate_bpm(env), 90, delta=3)


class TestPlan(unittest.TestCase):
    def test_cuts_on_beats(self):
        beats = [0.5 * i for i in range(1, 20)]
        segments = make_plan(beats, 10.0, ["a.mp4", "b.mp4"])
        self.assertEqual(segments[0].start, 0.0)
        self.assertEqual(segments[-1].end, 10.0)
        for seg in segments[1:]:
            self.assertIn(seg.start, beats)
        self.assertEqual([s.clip for s in segments[:4]],
                         ["a.mp4", "b.mp4", "a.mp4", "b.mp4"])

    def test_beats_per_cut(self):
        beats = [0.5 * i for i in range(1, 20)]
        segments = make_plan(beats, 10.0, ["a.mp4"], beats_per_cut=2)
        self.assertTrue(all(s.duration >= 0.9 for s in segments))

    def test_no_clips(self):
        with self.assertRaises(ValueError):
            make_plan([0.5], 1.0, [])


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg ausente")
class TestEndToEnd(unittest.TestCase):
    def test_analyze_and_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = os.path.join(tmp, "musica.wav")
            clip = os.path.join(tmp, "clip.mp4")
            out = os.path.join(tmp, "edit.mp4")
            # música sintética de 120 BPM: clique a cada 0,5 s
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "aevalsrc='if(lt(mod(t\\,0.5)\\,0.05)\\,"
                       "sin(2*PI*880*t)\\,0)':s=22050:d=6", audio],
                check=True)
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "testsrc=size=1280x720:rate=30:duration=6",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", clip],
                check=True)

            grid = analyze(audio)
            self.assertAlmostEqual(grid.bpm, 120, delta=4)
            self.assertGreater(len(grid.beats), 8)

            segments = make_plan(grid.beats, grid.duration, [clip])
            render(segments, audio, out)
            self.assertTrue(os.path.getsize(out) > 0)

            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height",
                 "-of", "csv=p=0", out],
                capture_output=True, text=True, check=True)
            self.assertEqual(probe.stdout.strip(), "1080,1920")


if __name__ == "__main__":
    unittest.main()
