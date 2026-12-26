import json,sys,glob
for R in glob.glob(sys.argv[1]+'/mock_*/*/solve/record.jsonl'):
    L=[json.loads(l) for l in open(R,encoding='utf-8') if l.strip()]
    G=[l for l in L if l['kind']=='graph']
    if not G: continue
    T=G[0]['tables']; P=G[0]['paths']
    if sys.argv[2] not in [t[2] for t in T] and len(sys.argv[2]): continue
    idx=[i for i,p in enumerate(P) if T[p[0]][0]==1]
    t=[l for l in L if l.get('phase')=='turn']
    print('==',R); print(' '.join(T[P[i][0]][2]+'>'+T[P[i][1]][2] for i in idx))
    for l in t: print('S' if l['state'] else '-',[ [x[1],x[4]] for x in l['state']][:0],'cost %.2f tick %.2f'%(l['cost'],l['tick']),'waits',[round(l['waits'][i],1) for i in idx],'sum %.1f'%sum(l['waits'][i] for i in idx),{k:l[k] for k in l if 'fresh' in k})
