# reads a run's logs, prints the results table (docs) from the proof lines
import re,sys,glob
order=['line','decoy','late join','loop','newest only','nobody reads','rare control','bursts','two lines','long chain','loop in a loop','wild','two speeds','crowd','nothing to gain','lost packets']
rows={}
for f in glob.glob(sys.argv[1]+'/*.log'):
    if f.endswith('direct.log') or f.endswith('rows.log'): continue
    for l in open(f,encoding='utf-8',errors='replace'):
        if l.startswith('proof'): p=[x.strip() for x in l.split('|')]; rows[p[1]]=(p[2],l)
print('| network | child | tick shorter, live | results later by | delivered | what came of it |\n|---|---|---|---|---|---|')
for n in order:
    if n not in rows: print('|',n,'| ? |'); continue
    ok,l=rows[n]; g=lambda r,d='':(re.search(r,l) or [None,d])[1]
    num=lambda s: '' if s=='' else '%.0f %%'%(100*float(s))
    child=num(g(r'"copy_gain":([\d.eE+-]+)')); live=g(r'live tick ([\d.-]+) %'); late=g(r'later by ([\d.-]+)'); d=g(r'delivered ([\d.]+)')
    did='kept' if '| kept' in l else 'only told, as asked' if 'only told' in l and 'copy refused' not in l else 'child refused' if 'copy refused' in l else 'left alone' if 'left alone' in l else 'no answer'
    kept=did=='kept'
    print(f'| {n} | {child} | {live+" %" if kept else ""} | {late+" ms" if kept else ""} | {d+" %" if kept else ""} | {did}{"" if ok=="ok" else ", MISS"} |')
