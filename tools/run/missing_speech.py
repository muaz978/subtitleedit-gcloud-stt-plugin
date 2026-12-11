"""List speech that BOTH fresh reads hear and the subtitle does not have ("fresh only" in compare.py, seen in read A and in
read B at the same place).

usage (from the work folder): python3 "$SCR/missing_speech.py" SRT [min_words=2] [out.json=build/missing_candidates.json]

Each read piece is aligned word by word with the subtitle (compare.py). A block of at least min_words words that the read
has and the subtitle lacks, not at a piece edge (6 s), counts for that read. A candidate needs a block in read A and a block
in read B that start within 1.5 s of each other. This also finds words squeezed into a stretch that has cues, not only
holes. The JSON holds ready inserts ({"after_cue", "start", "end", "text", "why"}, absolute seconds of read A's words):
check each one with `fview.py qc/fresh_a.json SRT T0 T1`, then put the real ones into accepted_wording.json (or the
structural step). Several repeats of the same sound ("hi hi", "Allah Allah") and swaps of one word are NOT listed here.
Quiet real speech that the reads cannot hear is not found either; that stays a flag for a person.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readsmatch import SC, EDGE  # noqa: E402
sys.path.insert(0, os.path.join(SC, "qc"))  # tools/qc
from compare import compare  # noqa: E402
from cues import parse_srt  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
cues = parse_srt(sys.argv[1])
min_words = int(sys.argv[2]) if len(sys.argv) > 2 else 2
out_path = sys.argv[3] if len(sys.argv) > 3 else "build/missing_candidates.json"


def blocks(letter):
    p = f"qc/fresh_{letter}.json"
    if not os.path.exists(p):
        sys.exit(f"need {p}")
    out = []
    for k, ws in json.load(open(p, encoding="utf-8")).items():
        r = compare(cues, k, ws)
        e = EDGE[letter]
        for o in r["ops"]:
            if not (r["t0"] + e <= o["t"] <= r["t1"] - e):
                continue
            if o["tag"] == "fresh only" and o["n_fresh"] >= min_words:
                out.append(o)
            elif o["tag"] == "swap" and o["n_fresh"] >= o["n_srt"] + min_words:     # reads have clearly more words
                out.append(dict(o, extra=True))
    return sorted(out, key=lambda o: o["t"])


A, B = blocks("a"), blocks("b")


def h(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}"


res, seen = [], set()
for a in A:
    m = [b for b in B if abs(b["t"] - a["t"]) <= 1.5]
    if not m or round(a["t"], 1) in seen:
        continue
    seen.add(round(a["t"], 1))
    prev = [c for c in cues if c["e"] <= a["t"] + 0.2]
    r = {"after_cue": prev[-1]["n"] if prev else 0, "start": a["t"], "end": round(a["t_end"] + 0.25, 2),
         "text": a["fresh"], "text_b": m[0]["fresh"],
         "why": "both reads hear it, no cue has it (missing_speech.py)"}
    if a.get("extra"):
        r["subtitle_has"] = a["srt"]
        r["why"] = "reads hear %d words where the subtitle has %d (missing_speech.py): take the exact times from fview.py" % (a["n_fresh"], a["n_srt"])
    res.append(r)
os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(res), "stretches that both reads hear and the subtitle lacks (written to %s)" % out_path)
for r in res:
    print(" %s  %.2f-%.2f  after cue %d  A: %s | B: %s%s" % (h(r["start"]), r["start"], r["end"], r["after_cue"], r["text"], r["text_b"],
          ("   [subtitle has: %s; times approximate]" % r["subtitle_has"]) if "subtitle_has" in r else ""))
