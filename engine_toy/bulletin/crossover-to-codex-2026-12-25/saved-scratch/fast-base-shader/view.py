"""Draws one view of the house with the built raster test and writes a PNG to F:\\scratch\\shader-views.
view.py <name> ex ey ez dx dy dz fov shader marks width height [shadows 0|1] [package]
Studio Phong's picture comes back as scene light and is put through Studio's own display curve (exposure 1, ACES,
sRGB); a live shader's picture already holds display values and is written as it is."""
import os, subprocess, sys, numpy as np
from PIL import Image
here = r"F:\scratch\shader-views"; os.makedirs(here, exist_ok=True)
name, args = sys.argv[1], sys.argv[2:13]
rest = sys.argv[13:]
if rest and rest[0] in ("0", "1"): args.append(rest.pop(0))   # the SHADOWS switch: 0 fast, 1 full
package = rest[0] if rest else r"F:\nogodsnomasters\studio-game\lit-full-house\game"
shader, w, h = int(args[7]), int(args[9]), int(args[10])
raw = os.path.join(here, name + ".f32")
env = dict(os.environ); env["PATH"] = r"C:\dev\Powershell\studio-game\build-next\Release;" + env["PATH"]
r = subprocess.run([r"C:\dev\Powershell\studio-game\build-next\Release\phong_raster_test.exe", package.replace("\\", "/"), raw, "--view", *args],
                   env=env, capture_output=True, text=True)
print((r.stdout + r.stderr).strip()[-600:])
a = np.fromfile(raw, dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]; os.remove(raw)
if shader == 0:
    a = np.maximum(a, 0); a = np.clip(a * (2.51 * a + .03) / (a * (2.43 * a + .59) + .14), 0, 1)
    a = np.where(a <= .0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - .055)
Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(here, name + ".png"))
