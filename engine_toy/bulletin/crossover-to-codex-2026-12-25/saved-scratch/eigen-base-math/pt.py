import sys,glob
def load(d):
    r={}
    for f in glob.glob(f'v-{d}/t*.csv'):
        for l in open(f):
            p=l.strip().split(','); v=[float(x) for x in p[2:]]; k=(p[0],p[1]); r[k]=[min(a,b) for a,b in zip(r[k],v)] if k in r else v
    return r
A,B=load('old'),load('new'); f=lambda x: f'{x:.0f}' if x<1e4 else f'{x/1e3:.1f}k' if x<1e6 else f'{x/1e6:.2f}M'
slow=[]
for k in A:
    if k not in B: print('no new',k); continue
    a,b=A[k],B[k]; c=[0,1,2,3,4] if len(a)==5 else [0]
    print('|',k[0].upper(),k[1],'|',' | '.join(f'{f(a[i])} / {f(b[i])} ({a[i]/b[i]:.1f}x)' for i in c),'|')
    slow+=[(k,i,f(a[i]),f(b[i])) for i in c if b[i]>a[i]*1.03]
print('slower by over 3 percent:',*slow,sep='\n  ')
