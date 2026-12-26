"""Turns the raw pictures in the work folder into png files. python sheet.py <work folder>"""
import numpy as np, os, sys
from PIL import Image
W=sys.argv[1].rstrip("/\\")+"/"
if os.path.exists(W+"thumbs.rgba"):
    v=np.fromfile(W+"thumbs.rgba","u1").reshape(-1,72,96,4); n=min(len(v),160); w=16
    sheet=Image.new("RGB",(w*98,((n+w-1)//w)*74),(29,42,50))
    for i in range(n): im=Image.fromarray(v[i],"RGBA"); sheet.paste(im,(i%w*98,i//w*74),im)
    sheet.save(W+"thumbs.png")
for f in os.listdir(W):
    if f.endswith(".rgba") and os.path.getsize(W+f)==1280*720*4: Image.frombytes("RGBA",(1280,720),open(W+f,"rb").read()).convert("RGB").save(W+f[:-5]+".png")
