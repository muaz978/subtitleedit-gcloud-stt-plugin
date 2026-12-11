import json,sys,os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qc"))  # tools/qc
from cues import parse_srt
cs=parse_srt(sys.argv[1]); thr=float(sys.argv[2]) if len(sys.argv)>2 else 12
edge={"a":6,"b":6,"c":2.5,"d":2.5}
for _r in "ab":
    if not os.path.exists(f"qc/fresh_{_r}.json"):
        sys.exit(f"STOP: qc/fresh_{_r}.json is missing (the reads are not finished): no verdict")
fr={r:json.load(open(f"qc/fresh_{r}.json")) for r in "ab"}
def words(r):
    out=[]
    for k,ws in fr[r].items():
        t0,t1=[float(x) for x in k.split("-")]
        for s,e,t in ws:
            if s is None or s<t0+edge[r] or s>t1-edge[r]: continue
            out.append((s,t))
    return out
W={r:words(r) for r in "ab"}
def h(t): return f"{int(t//3600)}:{int(t%3600//60):02d}:{int(t%60):02d}"
gaps=[(a["e"],b["s"]) for a,b in zip(cs,cs[1:]) if b["s"]-a["e"]>=thr]
if cs[0]["s"]>=thr: gaps.insert(0,(0,cs[0]["s"]))
print(len(gaps),"gaps of",thr,"s or more checked against both reads")
holes=0
for g0,g1 in gaps:
    cnt={r:sum(1 for s,t in W[r] if g0+0.3<s<g1-0.3) for r in "ab"}
    if sum(v>=3 for v in cnt.values())>=2:
        holes+=1; print(h(g0),round(g1-g0,1),cnt, " ".join(t for s,t in sorted(W['a']+W['b']) if g0<s<g1)[:140])
print("RESULT:",f"{holes} hole(s): gaps where both reads hear 3 or more words" if holes else "no hole: every gap is silent (or nearly) in both reads. The list ran to the end.")
