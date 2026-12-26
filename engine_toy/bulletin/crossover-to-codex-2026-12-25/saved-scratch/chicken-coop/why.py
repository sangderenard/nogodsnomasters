import re,sys
src=open('run.py').read().split("def policy")[0].replace("hens=int(sys.argv[1]); roam=sys.argv[2]=='1'; minutes=float(sys.argv[3])","hens=int(sys.argv[1]); roam=True")
exec(src)
def act(s,g):
    o,k,n,p,m=h.outputs(s,g); return (np.tanh((o*k)@w['input_weight']+w['hidden_bias'])*n.reshape(h.agents,6))@w['output_weight']+w['output_bias']
np.seterr(all='ignore'); names=['hens','plants','insects','decomposers']; dead={}; neg=None
F=h._transfer_requests; tally={}
for i in range(6000):
    a=act(s,g)
    if not np.isfinite(a).all(): print('first invalid action at %.1f s, agents %s'%(i*.1,np.unique(h.species[~np.isfinite(a).all(1)]))); break
    s2,g=h.advance(s,g,a,.1)
    if neg is None and (s2[:,2]<0).any(): neg=i; j=int(np.argmin(s2[:,2])); print('first negative stock at %.1f s: column %d = %.2e (agents end %d, waste from %d, grain from %d)'%(i*.1,j,s2[j,2],h.agents,h.waste[0],h.grain[0]))
    for k,o in enumerate(h.occupants):
        n=(s2[o,2]>=c.MIN_STOCK[k]).sum()
        if n==0 and k not in dead: dead[k]=i*.1; print(names[k],'all below their minimum at %.0f s'%(i*.1))
    if not np.isfinite(s2).all(): print('state invalid at %.1f s, fields'%(i*.1),[n for n,q in zip(c.STATE,s2.T) if not np.isfinite(q).all()],'agents',np.where(~np.isfinite(s2[:h.agents]).all(1))[0][:6]); break
    s=s2
# one second budget at the start, for each kind: eaten, eaten by others, lost to waste
s=h.initial_columns(); g=h.initial_genomes(); a=act(s,g); t=h._targets(s); r,*_=h._transfer_requests(s,a,t,.1)
d=np.array([.0028,.0008,.0011,.0012])
for k,o in enumerate(h.occupants): print('%-12s stock %.3f kg each, change %+.4f kg/s each, resting loss alone empties it in %3.0f s; within reach of food: %d of %d'%(names[k],s[o,2].mean(),r[o].mean(),s[o,2].mean()/d[k],(np.linalg.norm(s[t[o],:2]-s[o,:2],axis=1)<=np.array([.34,.44,.24,.31])[k]).sum(),len(o)))
print('same target shared by', {names[k]:int(len(o)-len(np.unique(t[o]))) for k,o in enumerate(h.occupants)})
