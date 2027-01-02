"""A trial: the laws Turing compiled for the processor (law/*.ll, read and left alone), linked into one program for an NVIDIA card.

In build/:  python ../cuda/link.py sm_86  then  ptxas -arch=sm_86 -O3 cuda/tick.ptx -o cuda/sm_86.cubin  then race.cpp.
The card has no C library: LLVM wants its maths by the names of NVIDIA's libdevice, so the calls to exp, pow and the like are named so as
they are read in. Everything else is the same law. Needs CUDA_PATH (12.4 was used) and llvmlite.
"""
import os, re, sys, pathlib, time, subprocess, collections
import llvmlite.binding as L
L.initialize_all_targets(); L.initialize_all_asmprinters()
T="nvptx64-nvidia-cuda"; ARCH=sys.argv[1]; tm=L.Target.from_triple(T).create_target_machine(cpu=ARCH, features="+ptx75", opt=3); DL=str(tm.target_data)
pathlib.Path("cuda").mkdir(exist_ok=True); lines=open("creatures.txt").read().split("\n"); i=next(i for i,l in enumerate(lines) if l.startswith("calls")); n=int(lines[i].split()[1]); calls=[]
for l in lines[i+1:i+1+n]:
    w=l.split(); calls.append((w[0],int(w[1])))
calls=[c for c in calls if c[0] not in ("notice","utter","speak")]
def fn(c): return "creature_"+c.split(":")[0]
settle=next(l.split()[1] for l in lines if l.startswith("chip creature_settling"))
c=['extern "C" {']+sorted({f"void {fn(k)}(void**, long long);" for k,_ in calls})+[f"void {settle}(void**, long long);",'void turing_validation_error(long long) { __nvvm_exit(); }','}']
c.append("""
struct Feed { int in, span; long long from, many; };
struct One { void*** tables; void** calm; double** s; const Feed* fed; int feeds, calm_set, calm_out, settle_out; long long calm_many, ticks; double settles; };
static inline void copy(double* to, const double* from, long long n) { for (long long i = 0; i < n; i++) to[i] = from[i]; }
static void tick(One& b) { const bool odd = b.ticks % 2; void*** t = b.tables;""")
for k,(name,paired) in enumerate(calls):
    if name=="heed": c.append(f"  if (!odd && b.settles > 0 && b.s[b.calm_set][2] > .5) {{ for (int i = 0; i < b.feeds; i++) copy((double*)b.calm[b.fed[i].in], b.s[b.fed[i].span]+b.fed[i].from, b.fed[i].many); {settle}(b.calm, 0); copy(b.s[b.calm_out], (double*)b.calm[b.settle_out], b.calm_many); }}")
    c.append(f"  {'if (!odd) ' if paired else ''}{fn(name)}(t[{k}], 0);")
c.append("""  b.ticks++; }
extern "C" __attribute__((nvptx_kernel)) void run(One* all, int many, int ticks) { const int i = __nvvm_read_ptx_sreg_ctaid_x()*__nvvm_read_ptx_sreg_ntid_x()+__nvvm_read_ptx_sreg_tid_x(); if (i < many) for (int k = 0; k < ticks; k++) tick(all[i]); }""")
open("cuda/tick.cpp","w").write("\n".join(c))
t=time.time(); clang=r"C:\Program Files\LLVM\bin\clang++.exe"
subprocess.run([clang,f"--target={T}","-march="+ARCH,"-O2","-nogpulib","-std=c++17","-Wno-unknown-cuda-version","-S","-emit-llvm","cuda/tick.cpp","-o","cuda/tick.ll"],check=True)
maths="acos acosh asin asinh atan atan2 atanh cos cosh exp log pow sin sinh tan tanh".split(); seen=collections.Counter()
def read(p):
    s=open(p,encoding="utf8").read()
    def sub(m): seen[m.group(1)]+=1; return "@__nv_"+m.group(1)+"("
    s=re.sub(r"@llvm\.(%s)\.f64\("%"|".join(maths),sub,s); s=re.sub(r"@(%s)\("%"|".join(maths),sub,s)
    d=set(); out=[]
    for l in s.split("\n"):                                       # the two names of one function are now one declaration
        if l.startswith("declare"):
            if l in d: continue
            d.add(l)
        out.append(l)
    m=L.parse_assembly("\n".join(out)); m.triple=T; m.data_layout=DL; return m
main=L.parse_assembly(open("cuda/tick.ll").read()); main.data_layout=DL; main.triple=T
used={fn(k) for k,_ in calls}
for p in sorted(pathlib.Path("law").glob("*.ll")):
    if p.stem in used or p.stem.startswith(settle): main.link_in(read(p))
bc=L.parse_bitcode(open(os.path.join(os.environ["CUDA_PATH"], "nvvm", "libdevice", "libdevice.10.bc"),"rb").read()); bc.triple=T; bc.data_layout=DL; main.link_in(bc)
for f in main.functions:
    if not f.is_declaration and f.name!="run": f.linkage="internal"
for g in main.global_variables:
    if not g.is_declaration: g.linkage="internal"
print("linked %.0f s"%(time.time()-t), dict(seen)); t=time.time()
o=L.create_pipeline_tuning_options(speed_level=3); pb=L.create_pass_builder(tm,o); pb.getModulePassManager().run(main,pb)
left=[f.name for f in main.functions if f.is_declaration and not f.name.startswith("llvm.")]; print("optimised %.0f s, not resolved:"%(time.time()-t), left)
ptx=tm.emit_assembly(main); open("cuda/tick.ptx","w").write(ptx); print("ptx %.1f MB, %.0f s"%(len(ptx)/1e6,time.time()-t))
