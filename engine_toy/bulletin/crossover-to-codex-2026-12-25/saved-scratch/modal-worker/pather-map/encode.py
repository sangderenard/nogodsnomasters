"""Size of the 24 real panoramas as 4K video, by keyframe spacing; and how fast any one frame comes back out."""
import subprocess,os,sys,json,time
def run(*a): return subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*a],capture_output=True,text=True)
rows=[]
for name,n in [(a,{"indoor":16,"garden":8}[a]) for a in sys.argv[1:]]:
    src=["-framerate","30","-i",f"{name}-%03d.png"]
    for label,c in (("x264 crf16 (the house's own setting)",["-c:v","libx264","-preset","medium","-crf","16"]),("hevc crf20",["-c:v","libx265","-preset","medium","-crf","20","-x265-params","log-level=error"]),("av1 crf28",["-c:v","libsvtav1","-preset","6","-crf","28"])):
        for g in (1,4,8,16):
            if g>n: continue
            f=f"{name}-{label.split()[0]}-{g}.mp4"; t=time.time(); r=run(*src,*c,"-g",str(g),"-pix_fmt","yuv420p",f)
            if r.returncode: print(name,label,g,"failed",r.stderr[-200:]); continue
            pk=json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v","-show_entries","packet=size,flags","-of","json",f],capture_output=True,text=True).stdout)["packets"]
            K=[int(p["size"]) for p in pk if "K" in p["flags"]]; Q=[int(p["size"]) for p in pk if "K" not in p["flags"]]
            print(f"{name:7s} {label:38s} key every {g:2d}: {os.path.getsize(f)/n/1e6:.2f} MB a frame; key {sum(K)/len(K)/1e6:.2f}, between {sum(Q)/max(1,len(Q))/1e6:.2f}; {time.time()-t:.0f} s",flush=True)
