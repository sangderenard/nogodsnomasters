# python loops.py <Nodus checkout>: loops whose body does floating point arithmetic on indexed values, by file.
import re,glob,os,sys,collections
os.chdir(sys.argv[1]); out=[]
for f in glob.glob('**/*.*',recursive=True):
    if not f.endswith(('.cpp','.h','.hpp')) or re.search(r'_ver_|imported_|compiled_table_|_cpython|tensor_math|/unsupported/',f.replace('\\','/')): continue
    L=open(f,encoding='utf-8',errors='replace').read().split('\n'); n=0; ln=[]; i=0
    while i<len(L):
        if re.search(r'\bfor\s*\(',L[i]):
            body=' '.join(L[i:i+7]); 
            ops=len(re.findall(r'\]\s*[\*\+\-/]|[\*\+\-/]=?\s*[\w\.\->]+\[|\]\s*[\+\-\*]=',body)); fn=len(re.findall(r'std::(exp|sin|cos|sqrt|pow|log|tanh|atan2|hypot|fma)\b',body))
            if ops+fn>=2: n+=ops+fn; ln.append((ops+fn,i+1))
        i+=1
    if n: out.append((n,len(L),f.replace('\\','/'),[x for _,x in sorted(ln,reverse=True)[:8]]))
for n,l,f,x in sorted(out,reverse=True)[:95]: print(n,l,f,x)
print(len(out),'files')
