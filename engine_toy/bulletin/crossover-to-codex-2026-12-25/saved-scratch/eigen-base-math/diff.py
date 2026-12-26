import sys,numpy as np
D={'f32':np.float32,'f64':np.float64,'i32':np.int32,'i64':np.int64}
def load(p):
    b=open(p,'rb').read(); i=0; r={}
    while i<len(b):
        j=b.index(b'\n',i); t,o,bad,n=b[i:j].decode().split(); r[t,o]=(int(bad),np.frombuffer(b[j+1:j+1+int(n)],D[t])); i=j+1+int(n)
    return r
def steps(a,b):
    I={4:np.int32,8:np.int64}[a.itemsize]; f=lambda x:(lambda i:np.where(i<0,np.iinfo(I).min-i,i))(x.view(I).astype(I)); return np.abs(f(a)-f(b))
A,B=load(sys.argv[1]),load(sys.argv[2]); same=0
for k in A:
    (x,a),(y,b)=A[k],B[k]
    if x and y: continue
    if x!=y: print(*k,'refusals',x,y); continue
    fl=a.dtype.kind=='f'; na=np.isnan(a) if fl else np.zeros(a.size,bool); nb=np.isnan(b) if fl else na
    d=(a!=b)&~(na&nb); z=(a==b)&(np.signbit(a)!=np.signbit(b))&~na if fl else na&False
    if not d.any() and not z.any(): same+=1; continue
    num=d&np.isfinite(a)&np.isfinite(b) if fl else d
    s=steps(a[num],b[num]) if fl and num.any() else np.array([0]); i=np.argmax(d) if d.any() else np.argmax(z)
    print(*k,f'differ {int(d.sum())} of {a.size}, most {s.max():.0f} steps, NaN or infinity {int((d&~num).sum())}, sign of zero {int(z.sum())}; e.g. {a[i]!r} -> {b[i]!r}')
print('the same to the bit:',same)
