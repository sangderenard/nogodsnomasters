import sys; sys.path[:0]=[".","tests"]
import test_soil_packing as T
for m in ("topsoil","clay-loam-subsoil","clay","concrete-sand"):
    n={k:T.settings(m)[k] for k in T.STATE}; worst=(0,)
    for rest in (2e3,4e3,8e3,1.5e4,2.5e4,4e4):
        for P in (1e4,3e4,1e5,2.3e5,5e5):
            if P<rest: continue
            f=lambda p:T.pack(solid=.8,packing=p,room=1.,settle=1.,reach=1.,pressure_pa=P,resting_pa=rest,water_l=0.,cell_l=T.CELL_L,**n)["packing_next"]
            a=f(n["loose_packing"]); b=f(a); c=f(b)
            worst=max(worst,(round(b-a,4),"third",round(c-b,6),"rest",rest,"P",P,"once",round(a,3)))
            if P<=2.3e5 and rest>=1.5e4 and b-a>1e-6: print("  ",m,rest,P,round(b-a,4))
    print(m,worst)
