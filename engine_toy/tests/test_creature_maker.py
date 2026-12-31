"""The creature maker's page, against the Python that weighs and stands up what it saves."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from creature import anybody, maker

NODE = shutil.which("node")
SAVE = """
const fs=require("fs"),[,,out,...asks]=process.argv,X=new Function(fs.readFileSync(PLANS,"utf8")+fs.readFileSync(SOLVE,"utf8")+";return {PLANS,layOut,build,weigh,forward,carried,skinned,stance,toGLB,Q,V,MADE}")();
const {PLANS,layOut,build,weigh,forward,carried,skinned,stance,toGLB,Q,V,MADE}=X,said={};
for(const ask of asks){const [n,p,more]=ask.split("|"),extra=more?JSON.parse(more):{},made={...MADE,...PLANS[n].made,...extra.made},b=layOut(PLANS[n],extra.shape||{}),body=build(b),w=weigh(body,b,made),t=PLANS[n].poses[p];
const turns=b.map((x,i)=>{const o=i?t[x.name]||t[x.stem]:t.root;return !o?Q.one:x.side==="R"&&!t[x.name]?Q.mirror(Q.degrees(o)):Q.degrees(o)}),pose={root:b[0].head,turns},W=forward(b,pose),P=new Float32Array(body.positions.length),N=new Float32Array(P.length);skinned(body,b,W,P,N);
const c=w.middles.reduce((s,m,i)=>V.add(s,V.mul(carried(W,b,i,m),w.mass[i]/w.total)),[0,0,0]);fs.writeFileSync(`${out}/${asks.indexOf(ask)}.glb`,toGLB(n,b,body,pose,made,[.8,.7,.6]));said[ask]={kg:w.total,com:c,span:body.span,margin:stance(P,c,1).margin}}
console.log(JSON.stringify(said));
"""


def save(folder, *asks):
    code = SAVE.replace("PLANS,\"utf8", json.dumps(str(maker.HERE/"plans.js"))+",\"utf8", 1).replace("SOLVE,\"utf8", json.dumps(str(maker.HERE/"solve.js"))+",\"utf8", 1)
    (folder/"save.js").write_text(code)
    said = json.loads(subprocess.run([NODE, folder/"save.js", folder, *asks], capture_output=True, text=True, check=True).stdout)
    return [(ask, said[ask], anybody.load(folder/f"{k}.glb")) for k, ask in enumerate(asks)]


@pytest.mark.skipif(not NODE, reason="needs node")
def test_page_and_python_weigh_alike(tmp_path):
    odd = json.dumps({"shape": {"bones": {"Neck": {"long": 1.7, "thick": .7}}}, "made": {"fat": .4, "surrounded_kg_m3": 600}})
    for ask, page, body in save(tmp_path, "Dog|Stand", "Dog|Sit", "Person|Crouch", "Hen|Roost", "Horse|Stand|"+odd):
        assert abs(body.skeleton.masses.sum()/page["kg"]-1) < .03, ask
        assert np.linalg.norm(body.center_of_mass()-page["com"]) < .012*page["span"], ask
    assert body.made.fat == .4 and body.made.surrounded_kg_m3 == 600


@pytest.mark.skipif(not NODE, reason="needs node")
def test_every_plan_is_understood_and_a_made_dog_stands(tmp_path):
    feet = {"Person": 2, "Dog": 4, "Horse": 4, "Cat": 4, "Elephant": 4, "Hen": 2, "Theropod": 2}
    made = {ask.split("|")[0]: body for ask, _, body in save(tmp_path, *(f"{n}|Stand" for n in feet))}
    for name, count in feet.items():
        s = made[name].stance()
        assert len(s["feet"]) == count and s["margin"] > 0, name
    d = made["Dog"].dynamics()
    high = d.root[1]
    for _ in range(180):
        d.step(1/120, 2)
    assert abs(d.root[1]-high) < .03 and np.abs(d.velocity).max() < .1


def test_the_page_is_one_file():
    text = maker.page()
    assert "/*PLANS*/" not in text and "/*SOLVE*/" not in text and "const PLANS" in text
