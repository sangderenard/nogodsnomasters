"""sheet.py out name1 name2 ... [--cols n]: the pictures of view.py side by side, each scaled to 640 wide."""
import os, sys
from PIL import Image
here = r"F:\scratch\shader-views"
args = sys.argv[1:]; cols = 3
if "--cols" in args: i = args.index("--cols"); cols = int(args[i+1]); del args[i:i+2]
out, names = args[0], args[1:]
tiles = [Image.open(os.path.join(here, n + ".png")).convert("RGB") for n in names]
tiles = [t.resize((640, round(640 * t.height / t.width)), Image.NEAREST) for t in tiles]
h = max(t.height for t in tiles); rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (640 * min(cols, len(tiles)), h * rows), (20, 20, 20))
for i, t in enumerate(tiles): sheet.paste(t, (640 * (i % cols), h * (i // cols)))
sheet.save(os.path.join(here, out + ".png"))
