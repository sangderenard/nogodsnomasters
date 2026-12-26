import json,re,collections
G='F:/nogodsnomasters/studio-game/lit-full-house/game/'
f=json.load(open(G+'faceplates.json'))
def walk(d):
    if isinstance(d,dict):
        if d.get('role')=='control': yield d
        else:
            for v in d.values(): yield from walk(v)
    elif isinstance(d,list):
        for v in d: yield from walk(v)
c=[x for x in walk(f['panels']) if x.get('machine')]
ids={x['id']:x for x in c}; parts=collections.defaultdict(list); subs=collections.Counter(); subof=collections.defaultdict(set); pose={}
inst=[];n=0
for line in open(G+'studio-property.sdl.txt',encoding='utf-8',errors='replace'):
    if line.startswith('map_projectile_part '):
        k=int(line.split(' ',2)[1]); name=line.split('"')[1]; base=re.sub(r'@[^/]*','',name)
        if base in ids: parts[base].append((k,name))
        else:
            b=base
            while '.' in b:
                b=b.rsplit('.',1)[0]
                if b in ids: subs[base[len(b):]]+=1; subof[b].add(base[len(b):]); break
    elif line.startswith('instance '): inst.append(line.split())
print(len(ids),'covered',sum(i in parts for i in ids)); print([ (i,ids[i]['machine']) for i in ids if i not in parts][:20]); print(subs.most_common(30))
print(inst[0]); mv=[i for i in parts if any(int(inst[k][4])!=0 for k,_ in parts[i])]; print(len(mv),'already move',mv[:6])
print(collections.Counter(len(v) for v in parts.values()))
print('----')
P=collections.defaultdict(list)
for i,v in parts.items():
    P[int(inst[v[0][0]][4])].append(i)
allp=collections.Counter(int(x[4]) for x in inst)
print('static',len(P[0]),'poses used',len(P)-1)
for p,v in sorted(P.items(),key=lambda t:-len(t[1]))[:14]: print(p,len(v),'controls of',allp[p],'instances',v[0],ids[v[0]]['machine'])
print('own pose alone:',sum(1 for p,v in P.items() if p and allp[p]==len(v)))
print('drag kinds static:',collections.Counter((ids[i]['drag'],ids[i]['rear']) for i in P[0]), P[0][:5])
