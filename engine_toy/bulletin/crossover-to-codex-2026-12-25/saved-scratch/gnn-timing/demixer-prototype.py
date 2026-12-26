import numpy as np, itertools, sys
fs=7680; hop=128; N=512; B=N//2+1; K=3; rng=np.random.default_rng(3); T=int(float(sys.argv[2]) if len(sys.argv)>2 else 40)*fs; eta=float(sys.argv[1])
t=np.arange(T)/fs
def lp(x,f):
    a=np.exp(-2*np.pi*f/fs); y=np.zeros_like(x); s=0.
    for i,v in enumerate(x): s=a*s+(1-a)*v; y[i]=s
    return y
def gate(rate,duty): 
    g=np.zeros(T); i=0
    while i<T:
        n=int(fs*rng.exponential(1/rate)*duty)+400; m=int(fs*rng.exponential(1/rate)*(1-duty))+200
        g[i:i+n]=rng.uniform(.4,1); i+=n+m
    return lp(g,12)
def voice(f0,rate):
    f=f0*(1+.15*lp(rng.standard_normal(T),2)*60); ph=np.cumsum(f)/fs; s=sum(np.sin(2*np.pi*h*ph)/h**.7 for h in range(1,int(3300/f0)))
    return s*gate(rate,.55)
S=np.stack([voice(118,3.),voice(211,4.),rng.standard_normal(T)*gate(5.,.35)]); S/=S.std(1,keepdims=True)
src=np.array([[1.2,2.1],[-1.6,1.4],[.3,-1.9]]); mic=np.array([[0,.12],[-.1,-.06],[.1,-.06]])*2
def air(s,d):
    F=np.fft.rfft(s,2*T); return np.fft.irfft(F*np.exp(-2j*np.pi*np.fft.rfftfreq(2*T,1/fs)*d/343.),2*T)[:T]/d
img=np.array([[air(S[j],np.linalg.norm(src[j]-mic[m])) for m in range(K)] for j in range(K)]); X=img.sum(0)
w=np.hanning(N+1)[:N]; E=np.exp(-2j*np.pi*np.outer(np.arange(N),np.arange(B))/N)*w[:,None]
lag=int(sys.argv[3]); W=np.tile(np.eye(K,dtype=complex)[...,None],(1,1,B)); Q=[W]*(lag+1); xi=np.full(B,1e-3); A=np.zeros((K,B),complex); A[:]=0; P=np.full((K,B),1e-3); out=np.zeros((K,T+N)); al=float(sys.argv[4]); c2=float(sys.argv[5])**2
for n in range((T-N)//hop):
    x=X[:,n*hop:n*hop+N]@E; V=Q[-1-lag]
    y=np.einsum('kmb,mb->kb',V,x); r=np.sqrt((abs(y)**2).sum(1,keepdims=True))+1e-2
    pw=(abs(x)**2).sum(0); xi=.97*xi+.03*pw; big=xi+pw+1e-3
    C=y.conj()[:,None]*V; D=C.sum(0)[None]-C
    u=np.sqrt(B)*y/np.sqrt(r**2+B*abs(y)**2/c2); W=W-eta*(u/np.sqrt(big))[:,None]*D; Q=(Q+[W])[-lag-1:]
    A=al*A+(1-al)*x[0]*y.conj(); P=al*P+(1-al)*abs(y)**2
    f=np.fft.irfft(y*A/P,N)*w*2/3; out[:,n*hop:n*hop+N]+=f
def sdr(a,b): c=(a@b)/(b@b); return 10*np.log10((c*c*(b@b))/((a-c*b)@(a-c*b)+1e-12))
for a,b in [(k,k+5) for k in range(0,T//fs,5)]:
    q=slice(a*fs+N,min(b*fs,T-N)); ref=img[:,0,q]; M=np.array([[sdr(out[k,q],ref[j]) for j in range(K)] for k in range(K)])
    best=max(itertools.permutations(range(K)),key=lambda P:sum(M[P[j],j] for j in range(K)))
    print(a,'before',[round(float(sdr(X[0,q],ref[j])),1) for j in range(K)],'after',[round(float(M[best[j],j]),1) for j in range(K)],best)
