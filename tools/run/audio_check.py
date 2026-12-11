# Needs numpy. If the default python3 has none (a package manager moved it up, 2026-11-03), run again under one that has.
import importlib.util
if importlib.util.find_spec("numpy") is None:
    import os, sys
    for alt in ("/usr/bin/python3", "/opt/homebrew/bin/python3.13", "/opt/homebrew/bin/python3.12"):
        if os.path.exists(alt) and os.path.realpath(alt) != os.path.realpath(sys.executable):
            os.execv(alt, [alt] + sys.argv)
    raise SystemExit("numpy is not installed for any python3 found; use a python3 that has it")
import numpy as np, sys, collections
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qc"))  # tools/qc
from cues import parse_srt
x=np.fromfile(sys.argv[2],dtype=np.int16).astype(np.float32)
hop=160; n=len(x)//hop
db=20*np.log10(np.sqrt((x[:n*hop].reshape(n,hop)**2).mean(1))+1e-3)
thr=np.percentile(db,25)+10
act=db>thr
ons=np.array([i/100 for i in range(40,n-41) if act[i] and not act[i-40:i].any()])
offs=np.array([i/100 for i in range(40,n-41) if act[i-1] and not act[i:i+40].any()])
cs=parse_srt(sys.argv[1]); ds=collections.defaultdict(list); de=collections.defaultdict(list); prev=-9
for i,c in enumerate(cs):
    nxt=cs[i+1]["s"] if i+1<len(cs) else 1e9
    b=int(c["s"]//300)*5
    if c["s"]-prev>=0.4:
        k=np.argmin(abs(ons-c["s"]))
        if abs(ons[k]-c["s"])<=1.2: ds[b].append(c["s"]-ons[k])
    if nxt-c["e"]>=0.4:
        k=np.argmin(abs(offs-c["e"]))
        if abs(offs[k]-c["e"])<=1.2: de[b].append(c["e"]-offs[k])
    prev=c["e"]
print("min  n  start_med  share<=0.15  end_med  mode_off  mode_share")
flags = []
for b in sorted(ds):
    v=np.array(ds[b]); e=np.array(de[b]) if de[b] else np.array([np.nan])
    # the most common start offset (0.1 s bins) and how many starts sit near it: a block shifted by a constant
    # (for example every cue 2.0 s late) leaves the median at zero when most cues of the window are right
    bins=np.round(v/0.1)*0.1; vals,counts=np.unique(bins,return_counts=True)
    mode=float(vals[counts.argmax()]); mshare=float((abs(v-mode)<=0.15).mean())
    print(f"{b:4d} {len(v):3d} {np.median(v):+.2f} {float((abs(v)<=0.15).mean()):.2f} {np.nanmedian(e):+.2f} {mode:+.1f} {mshare:.2f}")
    share0=float((abs(v)<=0.15).mean())
    if len(v)>=8 and abs(mode)>=0.5 and mshare>=0.25:
        flags.append(f"  SHIFT in the window from minute {b}: {mshare:.0%} of the starts sit {mode:+.1f} s from the audio onset (only {share0:.0%} are within 0.15 s)")
    elif len(v)>=8 and share0<0.6:
        flags.append(f"  LOOSE timing in the window from minute {b}: only {share0:.0%} of the starts are within 0.15 s of an onset")
print("RESULT:", "no shifted window" if not flags else f"{len(flags)} window(s) to look at:")
for f in flags: print(f)
if flags: print("  (+ means the subtitle starts LATER than the sound; find the block with fview.py / displace.py and retime it from the reads)")
