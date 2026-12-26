import sys
names=sys.argv[1].split(',')
T={}
for n in names:
    import glob
    for f in glob.glob(f'w-{n}*.csv'):
        if f not in (f'w-{n}.csv',) and not f.startswith(f'w-{n}.'): continue
        for l in open(f):
            p=l.strip().split(','); k=(p[0],p[1]); v=[float(x) for x in p[2:]]
            o=T.setdefault(k,{}).get(n); T[k][n]=[min(a,b) for a,b in zip(o,v)] if o else v
def f(x): return f'{x:.0f}' if x<1e5 else f'{x/1000:.0f}k'
slow=[]
for k,d in T.items():
    if any(n not in d for n in names): continue
    m=len(d[names[0]]); cols=[1,3,4] if m==5 else [0]
    print(f'{k[0]} {k[1]:22}', ' | '.join('/'.join(f(d[n][c]) for n in names) for c in cols))
    for c in range(m):
        if d[names[-1]][c]>d[names[0]][c]*1.03: slow.append((k,c,f(d[names[0]][c]),f(d[names[-1]][c])))
print('slower than built-in:'); [print(' ',*s) for s in slow]
