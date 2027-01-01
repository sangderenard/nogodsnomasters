import sys; sys.path[:0]=['.']
import numpy as np
from creature import live, window, anybody as A
who=sys.argv[1]; f=[f for n,g,f in window.stock() if f.stem==who][0]
h=live.Herd([A.load(f)])
for name in sys.argv[2:]:
    one=live.Live(h,h[0].body); S=one.spans; print('BUTTONS',who,name,'mass',S['mass'].sum().round(1),flush=True)
    if 'c' in name: one.crouch.strength=1.
    if 'b' in name: one.ease.core=1.
    if 'e' in name: one.ease.strength=.6
    if 's' in name: one.stepping.strength=1.
    if 't' in name: one.tremor.level='normal'
    if 'l' in name: S['adrift'][0]=.6
    for j in range(121):
        one.tick()
        if j in(0,2,6,12,24,40,60,90,120): print('SK',who,name,j,'com %.3f vy %.3f'%(S['sense'][18],S['sense'][13]),'load %.1f'%(S['contact_n'].sum()/S['mass'].sum()/9.81),'low %.2f'%S['ease_set'][5],'calm %.2f'%S['ease_set'][4],'eff %.2f'%abs(S['effort']/S['peak']).max(),'miss %.4f'%S['whole_set'][15],'tens',S['tension'].min().round(2),S['tension'].max().round(2),'tip %.2f'%S['tip'][1],'bent %.2f'%abs(S['setpoint']-S['stand']).max(),flush=True)
