import subprocess,time,os,sys,threading,json
PK="F:/nogodsnomasters/studio-game/lit-lab-house/game"; E=dict(os.environ,NODUS_VIDEO_PROFILE="1")
A={"pano":["t.bmp","--panorama"],"small1":["t.f32","--traversal"]}
def run(k):
    t=time.perf_counter(); p=subprocess.Popen(["./phong_raster_test.exe",PK,*A[k]],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,env=E); L=[]
    for l in p.stderr: L.append((round(time.perf_counter()-t,2),l.strip()[:150]))
    p.wait(); return round(time.perf_counter()-t,2),L
g=lambda:subprocess.run(["nvidia-smi","-i","0","--query-gpu=utilization.gpu,power.draw","--format=csv,noheader"],capture_output=True,text=True).stdout.strip()
b=time.time(); n=0
while time.time()-b<float(sys.argv[1]):
    for k in A:
        w=g(); T,L=run(k); print(k,"before",w,"whole",T,"|",[x for x in L][-4:] if n else L[-14:],flush=True)
    n+=1
