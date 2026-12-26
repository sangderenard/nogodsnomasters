import json,sys,numpy as np
for f in sys.argv[1:]:
    g=None;W=[];route=set()
    for l in open(f,encoding='utf8'):
        try:x=json.loads(l)
        except Exception:continue
        if x['kind']=='graph':
            if g is None:g=x
            elif len(g['tables'])!=len(x['tables']):break
        if x['kind']=='route':route=set(x['tables'])
        if x['kind']=='window' and 'us' in x and x.get('response',0)>0:W.append(x)
    if not W:print(f,'no felt windows');continue
    P=len(g['paths']);W=[w for w in W if len(w['waits'])==P]
    r=np.array([w['response'] for w in W]);fr=np.array([w['frame'] for w in W]);t=np.array([w['tick'] for w in W])
    ref=np.array([not w['state'] for w in W])
    q=lambda v:np.round(np.percentile(v,[10,50,90]),1).tolist() if len(v) else None
    w=np.array([x['waits'] for x in W]);rd=np.array([x['reads'] for x in W]);tk=np.array([x['ticks'] for x in W])
    on=np.array([p[0] in route and p[1] in route for p in g['paths']])
    act=(rd/tk[:,None]).mean(0)>.05
    corr=lambda a:round(float(np.corrcoef(np.argsort(np.argsort(a)),np.argsort(np.argsort(r)))[0,1]),2)
    print(f,'tables',len(g['tables']),'paths',P,'windows',len(W),'untouched',int(ref.sum()),'sound',sum(x['sound'] for x in W))
    print('  response untouched p10/50/90',q(r[ref]),'tried',q(r[~ref]),'| frame',q(fr[ref]),q(fr[~ref]),'| tick',q(t[ref]))
    print('  rank corr with response: tick',corr(t),'frame',corr(fr),'waits all active',corr(w[:,act].sum(1)),int(act.sum()),'waits on route',corr(w[:,act&on].sum(1)),int((act&on).sum()))
