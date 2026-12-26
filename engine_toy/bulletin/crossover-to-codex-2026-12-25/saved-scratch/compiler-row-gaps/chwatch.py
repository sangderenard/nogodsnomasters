"""Observation: which 'changed = True' lines fire in rounds after N. Patches the working file; caller restores it."""
import pathlib, re, sys
p = pathlib.Path("src/compiler/fortran_c_shell.py"); L = p.read_bytes().decode().replace("\r\n","\n").split("\n")
a = next(i for i, l in enumerate(L) if '"frame-fixed-point",' in l)
out = []
for i, l in enumerate(L):
    m = re.match(r"^(\s*)changed = True$", l)
    out.append(l)
    if m and a < i < a + 9500:
        out.append(f"{m.group(1)}print('CH', {i+1}, flush=True) if globals().get('_CHR', 0) > {sys.argv[1]} else None")
    if l == "        frame_round += 1" and a < i < a + 60:
        out.append("        globals()['_CHR'] = int(frame_round)")
p.write_bytes("\n".join(out).replace("\n","\r\n").encode())
