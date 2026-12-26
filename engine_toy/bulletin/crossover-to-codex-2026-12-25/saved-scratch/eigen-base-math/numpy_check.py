# Every result against NumPy, which is what Python's AbstractTensor answers with.
import sys,numpy as np
from diff_load import load,steps
A=[(3,257),(17,9),(2,3,31),(3,257),(64,1024)]; B=[(3,257),(17,1),(1,3,31),(1,1),(64,1024)]
F=dict(add=np.add,sub=np.subtract,mul=np.multiply,truediv=np.true_divide,floordiv=np.floor_divide,mod=np.mod,maximum=np.maximum,minimum=np.minimum,neg=np.negative,abs=np.abs,sqrt=np.sqrt,exp=np.exp,log=np.log,round=np.round,trunc=np.trunc,floor=np.floor,ceil=np.ceil,sin=np.sin,cos=np.cos,tanh=np.tanh)
np.seterr(all='ignore'); R=load(sys.argv[1])
for t in ('f32','f64'):
    def cut(v,S):
        o=[];i=0
        for s in S: n=int(np.prod(s)); o.append(v[i:i+n].reshape(s)); i+=n
        return o
    a=cut(R[t,'in0'][1],A); b=cut(R[t,'in1'][1],B); w=a[0].dtype.type(3); bad=[]
    for o,f in F.items():
        if (t,o) not in R: bad.append(o+' missing'); continue
        g=[]
        for x,y in zip(a,b): g+= [f(x)] if getattr(f,"nin",1)==1 else [f(x,y),f(x,w),f(w,x)] 
        r=R[t,o][1]
        p=np.concatenate([v.ravel() for v in g]); d=((p!=r)&~(np.isnan(p)&np.isnan(r)))|((p==r)&(np.signbit(p)!=np.signbit(r))&~np.isnan(p))
        fin=d&np.isfinite(p)&np.isfinite(r)
        if d.any(): i=int(np.argmax(d)); bad.append(f'{o}: {int(d.sum())} of {d.size}, most {int(steps(p[fin],r[fin]).max()) if fin.any() else 0} steps, not finite {int((d&~fin).sum())} (NumPy {p[i]!r}, Nodus {r[i]!r})')
    print(t,'all equal but:' if bad else 'all equal'); [print('  ',x) for x in bad]
