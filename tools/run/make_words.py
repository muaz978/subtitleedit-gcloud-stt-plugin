#!/usr/bin/env python3
"""Word timings for a delivered subtitle, taken from the fresh reads.

usage: make_words.py FINAL.srt OUT_words.json qc/fresh_a.json [qc/fresh_b.json ...]

Every word of every cue gets a start and end time. Where a read heard the same word inside the cue's
window, its time is used (read A first, then B, then C; words at least 6 s from a read piece's edge are
preferred). A word no read matched gets a time spread evenly between its matched neighbours inside
the cue, and is marked "est". The subtitle's own text is kept exactly; only times are added.
Output: {"subtitle", "reads", "words": [{"cue", "i", "w", "s", "e", "src"}], "stats"}.
"""
import difflib, json, re, sys, unicodedata

EDGE_S = 6.0
PAD_S = 1.5


def norm(w):
    w = unicodedata.normalize("NFC", w).lower().replace("i̇", "i")
    return re.sub(r"[^\w]", "", w)


def ts(x):
    h, m, s = x.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s.replace(",", "."))


def cues(path):
    out = []
    for b in re.split(r"\n\s*\n", open(path, encoding="utf-8-sig").read().strip()):
        L = b.splitlines()
        if len(L) < 2 or "-->" not in L[1]:
            continue
        a, z = L[1].split("-->")
        out.append((int(L[0]), ts(a), ts(z), " ".join(L[2:]).split()))
    return out


def read_words(path, tag):
    out = []
    for key, ws in json.load(open(path, encoding="utf-8")).items():
        a, b = (float(x) for x in key.split("-"))
        for s, e, w in ws:
            if s is None or not norm(w):
                continue
            e = e if e is not None else s + 0.3
            out.append((s, e, norm(w), tag, min(s - a, b - s) >= EDGE_S))
    return sorted(out)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    srt, out_path, reads = sys.argv[1], sys.argv[2], sys.argv[3:]
    tags = "abcdefg"
    R = [read_words(p, tags[i]) for i, p in enumerate(reads)]
    words, counts = [], {"est": 0}
    for n, s0, e0, toks in cues(srt):
        times = [None] * len(toks)
        keys = [norm(t) for t in toks]
        for rw in R:
            pool = [w for w in rw if s0 - PAD_S <= w[0] <= e0 + PAD_S]
            pool.sort(key=lambda w: (w[0], not w[4]))
            sm = difflib.SequenceMatcher(None, keys, [w[2] for w in pool], autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag != "equal":
                    continue
                for k in range(i2 - i1):
                    if times[i1 + k] is None and keys[i1 + k]:
                        w = pool[j1 + k]
                        times[i1 + k] = (max(s0, w[0]), min(e0, max(w[1], w[0] + 0.05)), "read_" + w[3])
        # fill the rest between matched neighbours, inside the cue
        i = 0
        while i < len(toks):
            if times[i] is not None:
                i += 1
                continue
            j = i
            while j < len(toks) and times[j] is None:
                j += 1
            lo = times[i - 1][1] if i > 0 else s0
            hi = times[j][0] if j < len(toks) else e0
            if hi < lo:
                hi = lo
            step = (hi - lo) / (j - i)
            for k in range(i, j):
                times[k] = (lo + (k - i) * step, lo + (k - i + 1) * step, "est")
            i = j
        for k, (t, (s, e, src)) in enumerate(zip(toks, times)):
            words.append({"cue": n, "i": k, "w": t, "s": round(s, 3), "e": round(max(e, s), 3), "src": src})
            counts[src] = counts.get(src, 0) + 1
    stats = {"cues": len({w["cue"] for w in words}), "words": len(words), **counts}
    json.dump({"subtitle": srt.rsplit("/", 1)[-1], "reads": [p.rsplit("/", 1)[-1] for p in reads], "words": words, "stats": stats},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
