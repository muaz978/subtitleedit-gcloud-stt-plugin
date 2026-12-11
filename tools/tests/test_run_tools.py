"""The helpers in tools/run find tools/qc by their own path and run from any work folder.

Synthetic data only: no network, no media, no gcloud.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

RUN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "run")

SRT = """1
00:00:20,000 --> 00:00:22,000
one two three

2
00:01:00,000 --> 00:01:02,000
four five six
"""

# A gap from 22 s to 60 s in which both reads hear speech well away from the piece edges.
READ = {"0-150": [[20.1, 20.5, "one"], [20.6, 21.0, "two"], [21.1, 21.5, "three"],
                  [30.0, 30.4, "lost"], [30.5, 30.9, "words"], [31.0, 31.4, "here"],
                  [60.1, 60.5, "four"], [60.6, 61.0, "five"], [61.1, 61.5, "six"]]}


class RunHelpers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.mkdir(os.path.join(self.dir, "qc"))
        with open(os.path.join(self.dir, "ep.srt"), "w", encoding="utf-8") as f:
            f.write(SRT)
        for r in "ab":
            with open(os.path.join(self.dir, "qc", f"fresh_{r}.json"), "w", encoding="utf-8") as f:
                json.dump(READ, f)

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, name, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(RUN, name), *args], cwd=self.dir,
                              capture_output=True, text=True, timeout=60)

    def test_gaps_finds_the_hole_both_reads_hear(self):
        p = self.run_tool("gaps.py", "ep.srt")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("1 hole(s)", p.stdout)
        self.assertIn("0:00:22 38.0", p.stdout)

    def test_gaps_stops_without_both_reads(self):
        os.remove(os.path.join(self.dir, "qc", "fresh_b.json"))
        p = self.run_tool("gaps.py", "ep.srt")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("STOP", p.stderr)

    def test_make_words_times_every_word(self):
        p = self.run_tool("make_words.py", "ep.srt", "words.json", "qc/fresh_a.json", "qc/fresh_b.json")
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(os.path.join(self.dir, "words.json"), encoding="utf-8") as f:
            out = json.load(f)
        self.assertEqual([w["w"] for w in out["words"]], ["one", "two", "three", "four", "five", "six"])
        self.assertAlmostEqual(out["words"][0]["s"], 20.1)

    def test_view_works_without_read_c_and_reports_a_broken_read(self):
        with open(os.path.join(self.dir, "qc", "fresh_b.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        p = self.run_tool("view.py", "ep.srt", "20:32")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("lost", p.stdout)
        self.assertIn("read B left out", p.stderr)

    def test_missing_speech_loads_qc_helpers(self):
        p = self.run_tool("missing_speech.py", "ep.srt", "2", "out.json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "out.json")))


if __name__ == "__main__":
    unittest.main()
