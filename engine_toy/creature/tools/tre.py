import sys; sys.path[:0]=['.','tests']
import numpy as np
import test_creature_settling as T
from creature import live, window, anybody as A
f=[f for n,g,f in window.stock() if f.stem==sys.argv[1]][0]
h=live.Herd([A.load(f)]); 
W=np.exp(-2j*np.pi*9*np.arange(240)/240)
for on in (0,1):
    one=live.Live(h,h[0].body); S=one.spans; one.calm.on=bool(on); n=len(S['sway']); L={k:[] for k in('shake','said','eff','tq','aq','q','com')}
    for i in range(480 if on else 480):
        one.shaking=.012*np.where(np.arange(n)%5==2,np.sin(2*np.pi*9*i/240),0.)
        one.tick()
        L['shake'].append(one.shaking*S['stiffness']); L['said'].append(S['said'].copy()); L['eff'].append(S['effort'].copy()); L['tq'].append(S['torque'].copy()); L['q'].append(S['q'].copy()); L['com'].append(S['coms'].copy()); L['aq'].append(S['known'].copy())
        if on and i in(100,150,200,250,300,400,479): print('TR',i,'said max/peak %.3f'%abs(S['said']/S['peak']).max(),'eff/peak %.2f'%abs(S['effort']/S['peak']).max(),'miss %.4f'%S['whole_set'][15],'up %.2f'%S['turn'][4])
    ph={k:(2/240*np.tensordot(W,np.array(v)[-240:],1)) for k,v in L.items()}
    pins=[p for p in np.argsort(-abs(ph['shake'])) if abs(ph['shake'][p])>0][:7]
    print('TR on',on,'coms mm',1e3*np.linalg.norm(ph['com'].reshape(-1,3),axis=1).mean().round(6))
    for p in pins+[x for x in np.argsort(-abs(ph['said'])) if x not in pins][:4]:
        z=lambda k:'%.3f<%4.0f'%(abs(ph[k][p])/S['peak'][p],np.degrees(np.angle(ph[k][p]/(ph['shake'][pins[0]]))))
        print('TR  pin',p,{k:z(k) for k in('shake','said','eff','tq','aq')},'q mrad %.2f'%(1e3*abs(ph['q'][p])))
