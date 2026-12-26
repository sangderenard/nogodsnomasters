import sys,numpy as np
D={'f32':np.float32,'f64':np.float64,'i32':np.int32,'i64':np.int64}
def load(p):
    b=open(p,'rb').read(); i=0; r={}
    while i<len(b):
        j=b.index(b'\n',i); t,o,bad,n=b[i:j].decode().split(); r[t,o]=(int(bad),np.frombuffer(b[j+1:j+1+int(n)],D[t])); i=j+1+int(n)
    return r
def steps(a,b):
    I={4:np.int32,8:np.int64}[a.itemsize]; f=lambda x:(lambda i:np.where(i<0,np.iinfo(I).min-i,i))(x.view(I).astype(I)); return np.abs(f(a)-f(b))
