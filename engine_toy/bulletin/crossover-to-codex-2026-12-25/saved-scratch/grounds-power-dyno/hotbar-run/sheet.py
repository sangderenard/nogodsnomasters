import numpy as np, os
from PIL import Image
if os.path.exists("F:/scratch/hl/thumbs.rgba"):
    v=np.fromfile("F:/scratch/hl/thumbs.rgba","u1").reshape(-1,72,96,4); n=min(len(v),160); w=16
    sheet=Image.new("RGB",(w*98,((n+w-1)//w)*74),(29,42,50))
    for i in range(n): im=Image.fromarray(v[i],"RGBA"); sheet.paste(im,(i%w*98,i//w*74),im)
    sheet.save("F:/scratch/hl/thumbs.png")
for k in ("empty","three","key2"): Image.frombytes("RGBA",(1280,720),open(f"F:/scratch/hl/hotbar-{k}.rgba","rb").read()).convert("RGB").save(f"F:/scratch/hl/hotbar-{k}.png")
