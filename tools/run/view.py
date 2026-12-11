#!/usr/bin/env python3
"""Show a stretch of a subtitle beside the fresh reads.
usage (from the WORK folder): view.py SRT T0:T1[:WHICH] ...   WHICH is any of S A B C (default all).
Read words within 6 s of a piece edge are marked ~ (edge artifacts are common there)."""
import json,re,sys
def parse(p):
    out=[]
    for b in re.split(r'\n\s*\n',open(p,encoding='utf-8-sig').read().strip()):
        L=b.split('\n'); a,z=L[1].split(' --> ')
        t=lambda s:(lambda h,m,x:int(h)*3600+int(m)*60+float(x.replace(',','.')))(*s.split(':'))
        out.append((int(L[0]),t(a),t(z),' '.join(L[2:])))
    return out
f=lambda t:f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:04.1f}"
R={}
for k in 'abc':
    try: d=json.load(open(f'qc/fresh_{k}.json'))
    except FileNotFoundError: continue  # read C is optional
    except json.JSONDecodeError as e:
        print(f'read {k.upper()} left out: qc/fresh_{k}.json is not valid JSON ({e})', file=sys.stderr); continue
    W=[]
    for key,v in d.items():
        a,b=map(float,key.split('-'))
        for w in v:
            if w[0] is None: continue
            W.append((w[0],w[2],min(w[0]-a,b-w[0])))
    W.sort(); R[k]=W
srt=sys.argv[1]; C=parse(srt)
for rng in sys.argv[2:]:
    p=rng.split(':'); T0,T1=float(p[0]),float(p[1]); which=p[2] if len(p)>2 else 'SABC'
    print(f'=== {f(T0)} to {f(T1)}')
    if 'S' in which:
        for n,a,b,t in C:
            if b>=T0 and a<=T1: print(f' S #{n} {f(a)} {a:.1f}-{b:.1f} {t}')
    for k,W in R.items():
        if k.upper() not in which: continue
        line=[];last=None
        for s,w,e in W:
            if T0<=s<=T1:
                if last is None or s-last>1.5: line.append(f'[{s:.1f}]')
                line.append(w+('~' if e<6 else '')); last=s
        print(f' {k.upper()}',' '.join(line))
