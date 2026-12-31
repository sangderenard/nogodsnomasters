# the compiled tick itself, in Python: does it stand, does the hop fire, what moves
import sys; sys.path[:0]=['.']
import numpy as np
from creature import live, window, anybody as A
who,sp=sys.argv[1],float(sys.argv[2])
f=[f for n,g,f in window.stock() if f.stem==who][0]
h=live.Herd([A.load(f)]); one=h[0]; one.stepping.strength=1.; one.crouch.strength=1.; one.ease.core=1.; one.ease.strength=.6; one.tremor.level='normal'; S=one.spans; n=len(S['sway'])
from creature import aware
S['adrift'][0]=aware.LETS
was=(0,0)
for j in range(480):
    if j==120: v=sp*one.tall**.5; one.shove(v*.8,v*.6)
    one.tick()
    now=(int(S['shift'][1]),int(S['stride'][1]))
    if now!=was or j%60==0 or 120<j<300 and j%15==0:
        print('NAT',who,j,'up %.2f'%S['turn'][4],'com',S['sense'][[15,16,18]].round(3),'tip %.2f'%S['tip'][1],'shift',now[0],'hop',now[1],'load',S['contact_n'].sum().round(1),'eff %.2f'%abs(S['effort']/S['peak']).max(),'miss %.4f'%S['whole_set'][15],'hops',S['stride'][4],'leaps',S['leap'][4].round(),'urge %.1f'%S['leap'][15],'water',S['yoke'][:3],flush=True); was=now
    if not np.isfinite(S['v']).all() or S['turn'][4]<.5: print('NAT',who,'down at',j,flush=True); break
