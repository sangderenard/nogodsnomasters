"""T4 on the exit face of the Light Table's sinusoidal phase slide.

Finite Gaussian illumination across the grooves, uniform along each groove.
A separate periodic plane wave tests the complex near field against the
Bessel series. A real pixel reads an integral of intensity across its width.
"""
from pathlib import Path
import json
import numpy as np
from scipy.special import jv
from camera_designer import wave_t4_calibrations as w, volume_march as vm
from drone_micro import PITCH, READOUT
from optical_bench_parts import phase_grating
from light_table_layout import _law
from plate_splitter import Plate

WAVES = np.array([365.,450.,532.,632.8,850.])*1.e-9


def exposure(spec, waves, *, stride=8, screen_m=.008, waist_m=.000060):
    period = spec["pitch_m"]
    n = vm.glass(spec["glass"]).index(waves)
    depth = np.pi*(n-1)*spec["relief_pv_m"]/waves
    # Native kernels accept fixed lane widths. Keep the wavelengths exact.
    dx = PITCH/stride
    x = (np.arange(2048*stride)-1024*stride+.5)*dx
    beam = np.exp(-(x/waist_m)**2)
    u = beam*np.exp(1j*depth[:,None]*np.cos(2*np.pi*x/period))
    blocks = []
    start = 0
    while start<len(waves):
        size = next(b for b in (32,16,8,4,3,1) if b<=len(waves)-start)
        idx = slice(start,start+size)
        blocks.append(w.propagate_line(u[idx],dx,screen_m,waves[idx]))
        start += size
    field = np.concatenate(blocks)
    sensor = (np.abs(field)**2).reshape(len(waves),-1,stride).sum(2)/(beam@beam)
    xp = x.reshape(-1,stride).mean(1)
    roi = np.abs(xp)<.5*READOUT[0]*PITCH
    results = []
    for lam,phi,power in zip(waves,depth,sensor,strict=True):
        def at(order):
            return _law("landing",m=order,wavelength=lam,pitch=period,dx=0.,dz=1.,
                        nx=0.,nz=1.,rx=1.,rz=0.,gx=0.,gz=screen_m,ux=1.,uz=0.)["slide"]
        orders = []
        for m in (-1,0,1):
            keep = roi&(xp>(at(m)+at(m-1))/2)&(xp<(at(m)+at(m+1))/2)
            measured = power[keep].sum()
            orders.append(dict(order=m,predicted_um=at(m)*1e6,
                observed_um=1e6*np.average(xp[keep],weights=power[keep]),
                predicted_fraction=float(jv(m,phi)**2),measured_fraction=measured))
        results.append(dict(nm=lam*1e9,phase_rad=phi,orders=orders,
            collected=power[roi].sum(),all_samples=power.sum()))
    return dict(results=results,x_m=x,field=field,sensor=sensor[:,roi],pixel_m=xp[roi])


def carpet(spec, wave, *, width=256, count=300):
    period = spec["pitch_m"]
    n = vm.glass(spec["glass"]).index(np.array([wave]))[0]
    phi = np.pi*(n-1)*spec["relief_pv_m"]/wave
    length = wave/(1-np.sqrt(1-(wave/period)**2))
    dx = period/32
    x = (np.arange(width)-width//2)*dx
    z = np.linspace(length/count,2*length,count)
    field = np.exp(1j*phi*np.cos(2*np.pi*x/period))
    tr = w.tracer([wave])
    near = np.stack([w.propagate_line(field,dx,d,[wave],tr=tr)[0] for d in z])
    flat = w.propagate_line(np.abs(field),dx,length/4,[wave],tr=tr)[0]
    error = w.phase_grating(wave,period,phi)
    return dict(x_m=x,z_m=z,near=near,flat=flat,talbot_m=length),error


def run(out):
    out.mkdir(exist_ok=True,parents=True)
    slide = phase_grating().build_graph()
    spec, = (n["optic"] for n in slide["nodes"] if "optic" in n)
    a = exposure(spec,WAVES,stride=4)
    b = exposure(spec,WAVES)
    layers,errors = carpet(spec,WAVES[2])
    report = dict(prescription=spec,screen_mm=8.,waist_um=60.,
        detector_pitch_um=PITCH*1e6,lines=b.pop("results"),complex_check=errors,
        max_pixel_change=float(np.max(np.abs(a["sensor"]-b["sensor"]))),
        plate=[Plate().measure(wave) for wave in WAVES])
    np.savez_compressed(out/"orders.npz",waves=WAVES,**b)
    np.savez_compressed(out/"near.npz",**layers)
    (out/"orders.json").write_text(json.dumps(report,indent=2,default=lambda o:o.item()))
    print(report["lines"][2],errors,flush=True)


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
