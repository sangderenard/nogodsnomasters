# Codex's ecosystem rules by themselves: its law is x + dt*rate, so that step is done here directly (no compile). The policy is
# flock_policy itself with the package's first weights and each organism's own connections, as the carrier would answer.
import sys,time; sys.path.insert(0,'F:/nogodsnomasters/engine_toy'); sys.path.insert(0,'F:/nogodsnomasters/turing')
import numpy as np, chicken_ecology as c, chicken_flock as f
hens=int(sys.argv[1]); roam=sys.argv[2]=='1'; minutes=float(sys.argv[3])
def euler(pieces,columns,**k):
    class M: pass
    m=M(); [setattr(m,n,columns[n]+k['round_dt']*columns[n+'_rate']) for n in c.STATE]; return m,None,[(k['round_dt'],)]
import types; fake=types.ModuleType('examples.llvm_dt_system'); fake.dt_system=euler; sys.modules['examples.llvm_dt_system']=fake; c.law_piece=lambda n:None
h=c.CoopEcosystem(hens,roam); s=h.initial_columns(); g=h.initial_genomes(); w=f.initial_examples(h.agents)[0]
def policy(s,g):
    o,k,n,p,m=h.outputs(s,g); return np.asarray(((o*k)@w['input_weight']+w['hidden_bias'])), n.reshape(h.agents,-1), m
start=s[:,2].sum(); t0=time.time(); steps=int(minutes*600); names='muck% well hopper total hens plants insects decomp waste soil'.split()
print('agents',h.agents,'state',h.shape); print('min  '+' '.join('%8s'%n for n in names)+'  living(h,p,i,d)')
for i in range(steps+1):
    x,n,m=policy(s,g); a=(np.tanh(x)*n)@w['output_weight']+w['output_bias']
    if i%max(1,steps//12)==0: print('%4.1f '%(i/600)+' '.join('%8.3f'%v for v in m),[int((s[o,2]>=c.MIN_STOCK[k]).sum()) for k,o in enumerate(h.occupants)])
    s,g=h.advance(s,g,a,.1)
print('kg made or lost %.2e'%(s[:,2].sum()-start),'ms a step %.2f'%(1000*(time.time()-t0)/steps),'hens moved to',np.round(s[:hens,:2],1).tolist())
