import struct,re,bisect
def text(p):
    b=open(p,'rb').read(); pe=struct.unpack_from('<I',b,60)[0]; n=struct.unpack_from('<H',b,pe+6)[0]; o=struct.unpack_from('<H',b,pe+20)[0]; q=pe+24+o
    ex=struct.unpack_from('<I',b,pe+24+112)[0]
    S=[struct.unpack_from('<4I',b,q+40*i+8) for i in range(n)]
    t=[s for i,s in enumerate(S) if b[q+40*i:q+40*i+5]==b'.text'][0]
    def off(r):
        for vs,va,rs,ro in S:
            if va<=r<va+max(vs,rs): return r-va+ro
    e=off(ex); nn=struct.unpack_from('<I',b,e+24)[0]; f,nm,od=struct.unpack_from('<3I',b,e+28); names={}
    for i in range(nn):
        r=struct.unpack_from('<I',b,off(nm)+4*i)[0]; z=off(r); w=b[z:b.index(b'\0',z)].decode(); k=struct.unpack_from('<H',b,off(od)+2*i)[0]; names[w]=struct.unpack_from('<I',b,off(f)+4*k)[0]
    return b[t[3]:t[3]+t[0]],names
a,na=text('F:/nogodsnomasters/studio-game/build-next/Release/frontend_shell.exe'); b,nb=text('F:/scratch/stacks/fs.exe')
print('sizes',len(a),len(b),'differ',sum(x!=y for x,y in zip(a,b)),'exports same',na==nb)
M=[]
for l in open('F:/scratch/stacks/fs.map',errors='replace'):
    m=re.match(r'\s*0001:[0-9a-f]+\s+(\S+)\s+([0-9a-f]{16})\s.*?(\S+)$',l)
    if m: M.append((int(m[2],16)-0x140000000,m[1],m[3]))
M.sort(); A=[x[0] for x in M]; import subprocess,sys
t=open('F:/scratch/stacks/all.txt',errors='replace').read().split('#### ')[1:]
want=sys.argv[1:]
for x in t:
    L=x.split('\n')
    if L[0].strip() in want:
        print('##',L[0])
        for l in L[1:]:
            m=re.match(r'\s*\d+ frontend_shell!(\S+?)\+0x([0-9a-f]+)',l)
            if m and m[1] in na:
                r=na[m[1]]+int(m[2],16); i=bisect.bisect_right(A,r)-1; print('  ',M[i][1][:150],hex(r-M[i][0]),M[i][2][-40:])
            elif 'frontend_shell' in l: print('   ?')
