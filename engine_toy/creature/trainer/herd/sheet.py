"""The poses as drawn: a row a motion, from the side."""
from library import *
from PIL import Image, ImageDraw
def draw(name):
    z = np.load(f"poses_{name}.npz"); d = kin.kin(name); s = d.skeleton; names = [k[:-7] for k in z.files if k.endswith("/angles")]; cell, many = 150, 10; im = Image.new("RGB", (cell*many, cell*len(names)), (14, 33, 36)); g = ImageDraw.Draw(im); k = d.constants
    size = .36*cell/max(1e-6, max(np.ptp(s.heads[:, 1]), .8*np.ptp(s.heads[:, 2])))*1.2
    for r, m in enumerate(names):
        n = len(z[m+"/angles"])
        for c in range(many):
            i = round(c*(n-1)/(many-1)); turn, at = s.forward(z[m+"/angles"][i], z[m+"/root"][i], z[m+"/turn"][i]); f, p, _ = places(body_law.NumPy, d.plan, k, z[m+"/angles"][i][d.pins], z[m+"/root"][i], z[m+"/turn"][i], np.zeros(6+len(d.pins)))
            mid = at[0, 2]; px = lambda q: (cell*c+cell*.5+(q[2]-mid)*size+.25*q[0]*size, cell*(r+1)-26-(q[1]-s.floor)*size+.12*q[0]*size); g.line([(cell*c+4, cell*(r+1)-26), (cell*(c+1)-4, cell*(r+1)-26)], fill=(70, 110, 110))
            for b, up in enumerate(s.parent):
                if up >= 0: g.line([px(at[up]), px(at[b])], fill=(240, 200, 110) if s.bones[b].name.endswith(".L") else (120, 190, 220) if s.bones[b].name.endswith(".R") else (240, 240, 235), width=3)
            q = p[d.plan["contact"]]+np.einsum("bij,bj->bi", f[d.plan["contact"]], k["touch"])
            for x, rad in zip(q, k["touch_radius"]): X = px(x); R = max(rad*size, 1.5); g.ellipse([X[0]-R, X[1]-R, X[0]+R, X[1]+R], outline=(110, 90, 80))
        g.text((6, cell*r+4), f"{name}: {m}", fill=(255, 200, 100))
    im.save(f"sheet_{name}.png")
for n in sys.argv[1:]: draw(n)
