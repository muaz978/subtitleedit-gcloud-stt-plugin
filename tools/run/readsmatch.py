"""Helpers that look words up in the fresh reads (qc/fresh_a.json, qc/fresh_b.json) by absolute time.

Used by templates/make_final.py (to accept or refuse reviewer retimes and inserts by what the reads really hear)
and by missing_speech.py. Run from the episode work folder.

Trusted words only: words closer than EDGE seconds to a piece edge are dropped (the first words of a piece come back
at the piece start, an artifact), the same rule as gaps.py and the episode workflow.
"""
import difflib, glob, json, os, sys

SC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")  # the tools folder
sys.path.insert(0, os.path.join(SC, "qc"))
from compare import norm  # noqa: E402

EDGE = {"a": 6.0, "b": 6.0, "c": 2.5, "d": 2.5}


def tok(text):
    return [t for t in (norm(w) for w in text.split()) if t]


class Reads:
    def __init__(self, folder="qc", letters="ab"):
        self.w = {}
        for r in letters:
            p = os.path.join(folder, f"fresh_{r}.json")
            if not os.path.exists(p):
                continue
            out = []
            for k, ws in json.load(open(p, encoding="utf-8")).items():
                t0, t1 = [float(x) for x in k.split("-")]
                e = EDGE.get(r, 6.0)
                for s, en, t in ws:
                    if s is None or s < t0 + e or s > t1 - e or not norm(t):
                        continue
                    out.append((s, en if en is not None else s, norm(t), t))
            self.w[r] = sorted(out)

    def window(self, r, t0, t1):
        return [x for x in self.w.get(r, []) if t0 <= x[0] <= t1]

    def support(self, text, t0, t1, slack=0.7):
        """For each read: share of the text's tokens that the read has inside [t0-slack, t1+slack]."""
        tk = tok(text)
        res = {}
        for r in self.w:
            have = [x[2] for x in self.window(r, t0 - slack, t1 + slack)]
            if not tk:
                res[r] = 0.0
                continue
            n = 0
            pool = list(have)
            for t in tk:
                if t in pool:
                    pool.remove(t)
                    n += 1
            res[r] = n / len(tk)
        return res

    def supported_by_both(self, text, t0, t1, need=0.6, slack=0.7):
        """True when the text is placed right: at least one read has `need` of its words inside the time span, and
        every other read hears some word there (a read may spell one word differently, as with a non-word variant)."""
        s = self.support(text, t0, t1, slack)
        if not s:
            return False, s
        busy = all(self.window(r, t0 - slack, t1 + slack) for r in self.w)
        return max(s.values()) >= need and busy, s

    def locate(self, text, around, radius=60.0, need=0.7):
        """Find the text's words in each read near time `around`; returns {read: (start, end, score)}."""
        tk = tok(text)
        out = {}
        if not tk:
            return out
        for r in self.w:
            ws = self.window(r, around - radius, around + radius)
            keys = [x[2] for x in ws]
            best = None
            for L in (len(tk), len(tk) + 1, max(1, len(tk) - 1)):
                for i in range(0, max(1, len(ws) - L + 1)):
                    seg = keys[i:i + L]
                    if not seg:
                        continue
                    sc = difflib.SequenceMatcher(None, tk, seg, autojunk=False).ratio()
                    if sc >= need and (best is None or sc > best[2]):
                        best = (ws[i][0], ws[min(i + L, len(ws)) - 1][1], sc)
            if best:
                out[r] = best
        return out
