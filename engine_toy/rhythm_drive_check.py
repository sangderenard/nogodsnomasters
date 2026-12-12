"""Each rhythm machine's two lanes, run off a 120 BPM 24 PPQN clock, encoded as SET frames on the RS-422 line
and decoded by the triple oscillator's servo card, its knobs driven by the card's analogue loop."""
import sympy as sp, numpy as np, time, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from crt_law_kit import s
import servo_card as sc
import sequencer_law, beat_law, arp_law

PULSE_S = 60.0 / 120.0 / 24          # 24 PPQN at 120 BPM
DT_LAW = PULSE_S / 2                 # a sample a clock edge
DT_SERVO = 0.0005

def lanes(module, state_stage, out_stage, over, seconds):
    laws = module.stage_laws()
    v = dict(module.PARAMS); v.update(over)
    st1 = [(str(e.lhs), e.rhs) for e in laws[state_stage]]
    st2 = [(str(e.lhs), e.rhs) for e in laws[out_stage] if str(e.lhs).startswith("lane_")]
    live = {n[:-5] for n, _ in st1} | {"clock_in", "reset_in"}
    fixed = {s(k): val for k, val in v.items() if k not in live}
    a = [(n, sp.sympify(e).xreplace(fixed)) for n, e in st1]
    b = [(n, sp.sympify(e).xreplace(fixed)) for n, e in st2]
    rows = []
    for i in range(int(seconds / DT_LAW)):
        v["clock_in"] = 5.0 if i % 2 == 0 else 0.0
        sub = {s(k): v.get(k, 0.0) for k in live}
        nxt = {n: float(sp.sympify(e).xreplace(sub)) for n, e in a}
        for n, val in nxt.items(): v[n[:-5]] = val
        sub = {s(k): v.get(k, 0.0) for k in live}
        rows.append({n: float(sp.sympify(e).xreplace(sub)) for n, e in b})
    return rows

def drive(rows, seconds):
    """The controller sends a SET when a lane's value or channel changes; the frame lands after its line time."""
    bank, dec = sc.Bank(15), sc.Decoder()
    sent, last, inflight = 0, {}, []
    t_law, k = 0.0, 0
    log = {"t": [], "target": {}, "knob": {}}
    t, n_servo = 0.0, int(seconds / DT_SERVO)
    line_free = 0.0
    for step in range(n_servo):
        t = step * DT_SERVO
        while k < len(rows) and k * DT_LAW <= t:
            targets = {}
            for lane in (1, 2):
                ch, val = int(rows[k][f"send_{lane}_channel"]), rows[k][f"send_{lane}_value"]
                if ch and last.get(lane) != (ch, round(val, 4)):
                    targets[ch] = val
                    last[lane] = (ch, round(val, 4))
            if targets:
                f = sc.set_frame(targets)
                start = max(t, line_free)
                line_free = start + sc.line_time_s(f)
                inflight.append((line_free, f))
                sent += 1
            k += 1
        for due, f in [x for x in inflight if x[0] <= t]:
            for cmd in dec.feed(f):
                bank.apply(cmd)
            inflight.remove((due, f))
        bank.step(DT_SERVO)
        if step % 4 == 0:
            log["t"].append(t)
            for lane in (1, 2):
                ch = last.get(lane, (0, 0))[0]
                if ch:
                    log["target"].setdefault(ch, []).append(bank.target_v[ch - 1] / sc.VREF)
                    log["knob"].setdefault(ch, []).append(bank.wiper_v()[ch - 1] / sc.VREF)
    return log, sent, dec.dropped

SEC = 3.0
cases = [
    ("Step sequencer: lane A pitch travel -> ch14 COARSE, lane B gate -> ch10 LEVEL 1",
     sequencer_law, "sequence", "voice",
     {"div": 2, "length": 7, "lane_1_channel_setting": 14, "lane_2_channel_setting": 10,
      **{f"step_{k + 1}_pitch": [0.1, 0.5, 0.3, 0.9, 0.2, 0.7, 0.4, 0.6][k % 8] for k in range(16)},
      **{f"step_{k + 1}_gate": [1, 1, 0, 1, 1, 0, 1, 0][k % 8] for k in range(16)}}),
    ("Beat pattern: lane A kick -> ch1 GAIN 1-1, lane B closed hat (PROB .6) -> ch5 GAIN 2-2",
     beat_law, "pattern", "triggers",
     {"div": 2, "lane_1_track_setting": 0, "lane_2_track_setting": 2, "track_3_prob": 0.6,
      "lane_1_channel_setting": 1, "lane_2_channel_setting": 5}),
    ("Arpeggiator: lane A degree -> ch15 FINE, lane B velocity (SWELL) -> ch13 AM DEPTH",
     arp_law, "arpeggio", "voice",
     {"div": 2, "accent": 3, "lane_1_channel_setting": 15, "lane_2_channel_setting": 13}),
]
fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
for ax, (title, mod, st, out, over) in zip(axes, cases):
    t0 = time.time()
    rows = lanes(mod, st, out, over, SEC)
    log, sent, dropped = drive(rows, SEC)
    print(f"{title}\n  {sent} SET frames, {dropped} dropped, law {time.time() - t0:.0f}s")
    for (ch, tgt), colour in zip(log["target"].items(), ("#2a6fdb", "#d9822b")):
        ax.step(log["t"], tgt, where="post", color=colour, lw=1, alpha=0.45, label=f"ch{ch} target (DAC)")
        ax.plot(log["t"], log["knob"][ch], color=colour, lw=1.8, label=f"ch{ch} knob (wiper)")
        err = np.abs(np.array(tgt) - np.array(log["knob"][ch]))
        print(f"  ch{ch}: settled error at frame ends {np.median(err):.4f} median")
    ax.set_title(title, fontsize=9, loc="left"); ax.set_ylim(-0.05, 1.05); ax.set_ylabel("travel")
    ax.legend(fontsize=7, loc="upper right", ncol=2); ax.grid(alpha=0.2)
axes[-1].set_xlabel("seconds (120 BPM, 1/16 steps of 125 ms; a motorised pot sweeps its full travel in about 0.67 s)")
plt.tight_layout(); plt.savefig(sys.argv[1], dpi=110)
