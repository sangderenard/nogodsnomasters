# Creature Body-Movement Solver: Critical Architecture & Algorithm Design Audit

- **Date:** 2026-12-31
- **Audited Branch (`nogodsnomasters`):** `remotes/origin/claude/magical-maxwell-t5njdi` (tip `38facf0d853b0725b9c4cb33560e8e91b248e1f5`, `engine_toy/creature/*`)
- **Paired Web/Runtime Branch (`turing`):** `remotes/origin/claude/magical-maxwell-t5njdi` (tip `4eb4586c4`, `examples/meowdoku/web/shove-the-creatures.html`)
- **Base Default Commit:** `a3d7efda` (`origin/nogodsnomasters`)
- **Related Context Noted:** `claude/holodeck-level` (landed at `a3d7efda` — exterior avatar battery pack, skull socket, tenth-unit charger, and Turing-compiled stiff rod cord)

---

## 1. Executive Summary

The **"Shove the creatures"** stack (`engine_toy/creature/*`) is an ambitious, morphology-agnostic articulated-body simulator and balance/reflex controller compiled through Turing to both native LLVM and WebAssembly. Any skinned `.glb` vertebrate, insect, or mechanical walker is weighed from enclosed volume (`anybody.py`), packed into a single fixed-extent compiled step (`72` pins, `28` bodies, `20` active contacts from `40` candidates), and driven by six layered analytical control laws plus an optional body-shaped graph neural network (`nerves.py` / `mindful.py`).

### What Works Exceptionally Well
1. **Morphology-agnostic weighing & single-binary compilation:** `anybody.py` derives per-bone mass, CoM, inertia tensors, soles, and torque ratings directly from arbitrary skinned meshes, and `live.py` compiles one uniform LLVM/WASM graph that runs a ladybug, a hen, a dog, a person, a horse, and a bipedal robot without recompiling per species.
2. **Generalized-coordinate articulated physics with implicit motor clamping:** `law.py` / `native.py` formulate dynamics in minimal joint coordinates $(q \in \mathbb{R}^{72},\, \text{hips} \in \mathbb{R}^3,\, \text{turn} \in SO(3))$ with reflected rotor inertia and a 4-round active-set implicit PD solve inside a speed-faded torque envelope — eliminating joint separation and explicit-Euler blowup.
3. **Principled physical decomposition:** Separating centroidal CoP righting (`righting.py`), narrowband resonance vs. broadband rock cancellation (`resonance.py`), Gauss minimum-kinetic-energy counterweight swinging (`counterweight.py`), and body-topology message passing (`nerves.py`) avoids ad-hoc animation hacks.

### Core Diagnosis (Why the Movement Solver Plateaus)
Despite strong individual components, **the combined body-movement solver is bottlenecked by how its subsystems compose rather than by any single equation**:

1. **Five incompatible controllers superpose onto one scalar angle-offset bus (`sway[]`)** by converting desired torques into virtual angle offsets $\Delta q = \tau / K$, without a unified torque/contact arbiter and while downstream `poise` and `Tranquil` rescale `stiffness`, `damping`, `target`, and `want` underneath them.
2. **The righting law (`share` + `owe`) enforces quasi-static, zero-spin ground forces** ($\sum F_y = m g$, $\dot{H} = 0$, no friction cone check) and pushes down on feet that `stepping` is simultaneously trying to lift.
3. **Stepping (`leg` → `reach` → `carry` → `plan`) is purely kinematic and destructively overwrites `stand[pin] = q[pin]` on every touchdown**, ratcheting creatures into permanent bent/splayed postures and invalidating `Crouch`'s static precomputed IK offsets.
4. **The GNN (`nerves.Mind`) runs at 30 Hz (33.3 ms zero-order hold) and replaces the entire 120 Hz `sway[]` bus** — introducing up to 180° phase lag in the 7.5–30 Hz structural band while analytical state machines (`plan`, `foot_brace`, `Crouch`, `Tranquil`) keep mutating `target`, `setpoint`, `stand`, `stiffness`, and `damping` behind the network's back.
5. **Post-teacher RL/evolution (`winners.py`) freezes 99.91% of the GNN** (`52,560` of `52,608` parameters) and only nudges the single 48-element linear readout column `O[:, EFFORT]`.
6. **Empirical smoking gun in shipped evolved weights:** When `evolve.py` optimizes the 52 law scales and stepping knobs against pain + falling on the real simulator, evolution systematically **suppresses the stacked reflex/stepping laws**:
   - On **`person.npz`**: `catch edge` is pushed to **`×3.866`**, `shift edge` to **`×2.236`**, `settle trunk` cut to **`×0.367`**, `swing limbs` cut to **`×0.372`**, `crouches` cut to **`×0.547`**, `slack trunk` cut to **`×0.269`**, while `balance trunk` is raised to **`×2.271`**.
   - On **`hen.npz`**: all five top-level auxiliary laws are driven straight to the `-3.0` log floor (`lets go ×0.050`, `braces ×0.059`, `shifts ×0.062`, `crouches ×0.067`, `steps ×0.075`), cutting jerk damage by **70%** (`16.46 → 4.95`) and improving total score from `1.031` to `0.760`.

---

## 2. Full Closed-Loop & Training Network Diagram

The diagram below traces the exact execution order in `live.py:ORDER` (`PAIRED` runs every 2nd physics tick = `120 Hz / sqrt(h)`; `Mind` runs every `EVERY = 8` ticks = `30 Hz / sqrt(h)`), every shared state bus, and all three offline optimization loops:

```mermaid
flowchart TD
    %% ================= PLANT (240 Hz / sqrt(h)) =================
    subgraph PLANT["Physics Plant — 240 Hz / sqrt(h) (law.py, native.py, live.py:SETTLE)"]
        FK["motion: Forward Kinematics, Pin Axes, Recursive Spin/Bend/Rush"]
        MASS["masses: World Inertia I(q), Body Jacobians Jv/Jw, Mass Matrix M(q), Bias Load"]
        DRV["drives: Implicit PD + 4-Round Active-Set Motor Torque Clamp"]
        TCH["touch + contact: 60-Round Cold-Started FISTA Impulse Friction Cone"]
        INT["settle: Semi-Implicit Euler q/v/hips + SO(3) Cayley & Gram-Schmidt Turn"]
        HURT["hurt: 4-Channel Pain (Impact, Overextension, Overexertion, Jerk EMA^2)"]
        FK --> MASS --> DRV --> TCH --> INT --> HURT
    end

    %% ================= SENSING (120 Hz / sqrt(h)) =================
    subgraph SENSE["Proprioception & Exteroception — 120 Hz (PAIRED)"]
        CHOOSE["choose: Hard-Sort 20 Lowest of 40 Contact Candidates"]
        FEEL["feel + bearing: CoM, Trunk Centre, EMA Drift, Yaw-Local Upright Errors"]
        SEE["see + footing + past: 2x6 Eye Rays, Foot Loads, 24-Dir Capture-Point Tipping Ring"]
        EARS["Tranquil.feel: 2 Head Ears (Slow 4-Sample Finite-Diff Accel & Spin -> calm/quiet)"]
    end

    INT -->|"q, v, hips, turn, contact_n"| FK
    FK --> CHOOSE --> FEEL --> SEE
    FK --> EARS

    %% ================= ANALYTICAL LAWS (120 Hz) =================
    subgraph LAWS["Parallel Analytical Laws — 120 Hz (Convert Desired Torques to Angle Offsets on sway[])"]
        OWE["Righting (share + owe): 40-Rd CoP PG + Zero-Spin CoM Force -> tau/K (clip +-0.7 rad)"]
        CALM["Calm (resonance.settling): 32-Sample Hann FFT (7.5-30Hz) + Lag-16 Trust + Rock Damper + CG Redistrib -> tau/K"]
        SWING["Swing (counterweight.swinging): Overhang > 0.85 Edge -> Planted-Foot Gauss Min-KE + Cost Reg -> tau/K"]
        STEP["Stepping x2 (shift + catch): LIPM exp(w*t) Aim -> Push-Off Kick -> Quintic Arc -> 6x6 Kinematic IK -> tau/K"]
        CROUCH["Crouch: Static Precomputed IK Offset -> target = stand + amt*change"]
        TRANQ["Tranquil: Tension Scale (Slack / Core Brace / Local Yield) + Impedance-Compensated want()"]
    end

    FEEL --> OWE
    FEEL --> CALM
    FEEL --> SWING
    SEE --> STEP
    EARS -->|"alarm = 1 - calm"| CROUCH
    EARS -->|"quiet / calm"| TRANQ
    INT -->|"torque, v (giving way)"| TRANQ

    %% ================= NEURAL LAYER (30 Hz) =================
    subgraph NEURAL["Body-Shaped GNN — 30 Hz (EVERY=8 ticks, Zero-Order Hold)"]
        NOTICE["notice: 73 Nodes (Brain + 72 Joints), 4-Step Past Buffer, asinh + Z-Score"]
        GNN["nerves.forward: 3-Round Gated MPNN (near, up=0.8^d, down=0.8^d, H=48, 52.6k params)"]
        UTTER["utter: sinh(out[effort]) * peak / K -> mind_effort[]"]
        NOTICE --> GNN --> UTTER
    end

    FEEL --> NOTICE
    SEE --> NOTICE
    HURT --> NOTICE

    %% ================= ACTUATION BUSES =================
    SWAY_BUS(("sway[] Angle-Offset Bus (rad)"))
    TARGET_BUS(("target / setpoint / stand Bus"))
    IMP_BUS(("stiffness / damping / firm / soak Bus"))
    POISE["poise: Pose Indifference (free*(q-setpoint)) + Landing firm/soak Division"]
    TREMOR["Tremor: 1-12 Hz Unobserved Band-Passed Motor Noise -> shaking[]"]

    OWE -->|"scale[balance]"| SWAY_BUS
    CALM -->|"scale[settle]"| SWAY_BUS
    SWING -->|"scale[swing]"| SWAY_BUS
    STEP -->|"adds IK delta; zeroes Calm said[] only"| SWAY_BUS
    STEP -.->|"ON LANDING: overwrites target=setpoint=stand=q"| TARGET_BUS
    CROUCH --> TARGET_BUS
    UTTER -.->|"IF Mind active: REPLACES entire sway[] (30 Hz ZOH)"| SWAY_BUS

    SWAY_BUS --> POISE
    TARGET_BUS --> POISE
    STEP -->|"foot_brace"| IMP_BUS
    TRANQ -->|"tension"| IMP_BUS
    POISE -->|"want[]"| DRV
    TRANQ -->|"rewrites want[]"| DRV
    IMP_BUS --> DRV
    TREMOR -->|"+shaking[]"| DRV

    %% ================= OFFLINE OPTIMIZATION =================
    subgraph TRAIN["Offline Training & Evolution Loops"]
        EVOLVE["evolve.py: Antithetic ES on 52 Law Scales & Step Knobs vs Pain + Down"]
        PRACT["practise.py: DAgger Imitation of Analytical Laws (heard 0 -> 1)"]
        WIN["winners.py: Antithetic ES on ONLY 48-Dim Output Column O[:, EFFORT] (0.091% of GNN)"]
    end

    HURT -.-> EVOLVE
    EVOLVE -.->|"updates scale[], step.k, swing cost"| LAWS
    SWAY_BUS -.->|"teacher labels (taught)"| PRACT --> GNN
    HURT -.-> WIN -.->|"nudges O[:, EFFORT] only"| GNN
```

---

## 3. Subsystem-by-Subsystem Mathematical Audit

### 3.1 Physics Plant (`law.py`, `native.py`, `live.py:SETTLE`)
- **Fixed uniform padding (`live.py:ROOM`):** `N = 72` pins (`F = 78` DoFs including 6 floating-base hip velocities), `M = 28` bodies, `P = 20` active contact slots selected from `A = 40` candidate contact points (`SURFACES = 8`).
- **Time scaling (`dynamics.py`):** Step size scales dynamically with the creature's inverted-pendulum natural period `beat = sqrt(tall)` where `tall` is CoM height:
  - Physics substep: $\Delta t = \text{beat} / 240$ (`4.17 ms` for a 1 m CoM height).
  - Control/reflex cadence (`PAIRED`): $2 \Delta t = \text{beat} / 120$ (`8.33 ms`).
  - Neural cadence (`record.EVERY = 8`): $8 \Delta t = \text{beat} / 30$ (`33.33 ms`).
- **Implicit motor-clamped drive solve (`law.py:130-151`, `DRIVE_ROUNDS = 4`):**
  Solves the articulated equations of motion with reflected rotor inertia $I_{\text{rotor}}$, joint stops, and implicit PD stiffness/damping:
  $$\Big(M(q) + \operatorname{diag}\big(0_6,\, I_{\text{rotor}} + \Delta t(b_{\text{drag}} + b_{\text{stop}} + \ell D) + \Delta t^2(k_{\text{stop}} + \ell K)\big)\Big)\,\dot{v} = \tau_{\text{passive}} + \tau_{\text{drive}} - h(q, v)$$
  Active-set mask $\ell_i \in \{0, 1\}$ drops any saturated joint out of the implicit diagonal once its implied torque exceeds the back-EMF-faded motor envelope $[\text{floor}_i, \text{ceiling}_i]$, pinning that joint to its saturated torque for the remaining rounds.
- **Contact impulse solve (`law.py:153-182`, `CONTACT_ROUNDS = 60`):**
  Computes $J_c \in \mathbb{R}^{3P \times F}$, solves $S = M_{\text{eff}}^{-1} J_c^\top$, forms the Delassus matrix $G = J_c S$, symmetrically preconditions $A = D_s G D_s$ with $D_s = \operatorname{diag}(G_{ii}^{-1/2})$, and runs 60 rounds of Nesterov-accelerated projected gradient (FISTA) onto the 3D Coulomb cone ($\|f_t\| \le \mu f_n,\, f_n \ge 0$) from `push = 0` with step size $\alpha = 1 / \max_i \sum_j |A_{ij}|$.
- **Post-contact torque refresh:** After applying contact impulses `after = after + S @ impulse`, motor torques are re-evaluated at `after[6:]` (used by `hurt`, `Tranquil`, `Tremor`, and `notice`).

### 3.2 Centroidal CoP Righting (`righting.py`, `live.py:FEEL/BEARING/SHARE/OWE`)
- Computes filtered CoM velocity `drift` (EMA with `FEEL_S = 0.06 s * beat`) and instantaneous capture point:
  $$\mathbf{x}_{\text{aim}} = \mathbf{g} + \text{CATCH}\,(\mathbf{x}_{\text{com}} - \mathbf{g}) + \text{CHASE}\,\frac{\dot{\mathbf{x}}_{\text{com}}}{\omega}, \qquad \omega = \sqrt{\frac{g}{\max(y_{\text{com}} - y_{\text{floor}},\, 0.3\,\text{tall})}}$$
- `SHARE` runs `40` rounds of projected gradient over all contacts with $y_i < y_{\text{ground}} + 0.012\,\text{tall}$ to find nonnegative vertical shares $u_i \ge 0$, $\sum u_i = 1$, minimizing $\|\sum u_i \mathbf{p}_i - \mathbf{x}_{\text{aim}}\|^2$ plus a `0.01` uniform regularizer.
- Horizontal ground forces are assigned strictly collinear with the CoM vector:
  $$\mathbf{F}_i = m g\, u_i \begin{bmatrix} (x_{\text{com}} - x_{\text{bear}})/\text{rise} \\ 1 \\ (z_{\text{com}} - z_{\text{bear}})/\text{rise} \end{bmatrix}$$
- `OWE` maps gravity + ground reaction wrench onto joint torques via $J^\top$, adds trunk/head upright orientation proportional-derivative errors (`answers`, `rights`), divides by `stiffness[motor]`, clips to `±EFFORT_MOST` (`±0.7 rad`), and writes `sway[motor]`.

### 3.3 FFT Resonance Settling & Slow-Rock Momentum Canceller (`resonance.py`, `live.py:Calm`)
- Tracks `4` tetrahedral inertia-matched "ghost" points per body (`4 * 28 = 112` nodes) over a `WINDOW + LAG + 1 = 49`-sample ring buffer alongside past `said`, `known`, and `q`.
- Uses Hann-windowed DFT over bins `2..12` (`7.5–30 Hz` at 120 Hz) with single-sample phase-difference sub-bin frequency estimation (`turn + slip`) and power-weighted averaging (`power^2 * near^2`) to predict node acceleration at `lead = 1` sample ahead.
- Projects inertial + motor-spring/damper torque through **planted-foot constrained Jacobians** (`planted` solves a `6×6` weighted floating-base compliance system via CG so loaded feet stay fixed).
- Subtracts intentional torques (`pick_mine + pick_known`), gates narrowband response by phase-consistency `trust^SURE` against `LAG = 16` samples earlier so transient shoves are not misclassified as steady vibration, adds a linear-slope momentum damper for 2–6 Hz slow rock, and redistributes any torque clipped at `0.25 * peak` across dynamically coupled joints via CG.

### 3.4 Counterweight Swinging (`counterweight.py`, `live.py:Swing`)
- Computes capture-point overhang beyond `0.85 * edge` along the instantaneous tipping ray (`p`-norm smooth max over near contacts).
- Masks out all leg joints (`catches`) and any joint bearing `> 2%` weight (`bears`).
- Solves a Gauss minimum-kinetic-energy weighted pseudoinverse over free limbs (`head, trunk, arms, tail`) to generate angular momentum rate $\dot{H}$ about the tipping edge (`PUSH = 0.0, TURN = 1.0`, critically damped return when overhang subsides).
- Commit `38facf0d` added a uniform per-joint inertia floor `cost * mean_inertia` (`COST = 3.0`) because pure kinetic-energy weighting favored light distal hands whipping stop-to-stop in 0.1 s.

### 3.5 Two-Urge Overlapping Stepping (`aware.py:PAST/GOALS/DECIDE/PLAN/LEG/REACH_/CARRY`)
- Runs the same 6 kernels twice per control tick (`:shift` first, then `catch`):
  - `SHIFT`: triggers earlier (`edge = 0.6`), shorter/lower (`air = 0.16`, `lift = 0.03`), partial step (`part = 0.6`), no push-off kick.
  - `CATCH`: triggers at the support edge (`edge = 1.0`, wait `waits = 0.5` into an active shift), full mirror step (`part = 1.0`), pre-lift loaded-foot push-off kick (`KICK = 0.6 * load` for `KICKS = 0.08 * beat`), `AIR = 0.30`, `LIFT = 0.07`.
- **Footstep target (`GOALS`):** Evaluates LIPM divergence $\mathbf{e} = \mathbf{p}_{\text{stance}} + (\mathbf{x}_{\text{capture}} - \mathbf{p}_{\text{stance}})\, e^{\omega t_{\text{left}}}$, clamps against hip crossing (`inward`) and reach (`0.62 * tall`), and picks the lowest-cost unreserved foot (commit `38facf0d` added `other[26]` arbitration so `catch` never grabs a foot chosen by `shift` on the same tick).
- **Swing tracking (`LEG` → `REACH_` → `CARRY`):** Tracks a 5th-order quintic arc + $16 t^2(1-t)^2$ lift hump via a 6×6 damped least-squares Jacobian inverse (`J^T (J J^T + 0.001 tall^2 I)^-1`), converts `(goal_q - setpoint + (D/K)*qd - said/K)` into an additive offset on `sway[]`, and zeroes `Calm`'s `said[]` on the moving leg.
- **Touchdown & landing brace (`PLAN`):** Once `t > 0.6` and the foot reports ground contact (or `t > 1.6`), overwrites `target[pin] = setpoint[pin] = stand[pin] = q[pin]` on all loaded/landed legs and triggers exponential landing stiffening (`firm`, `soak` fading over `HOLDS = 0.35 * beat`).

### 3.6 Vestibular Alarm, Bracing, Crouch, Pose Indifference & Tremor (`tranquil.py`, `crouch.py`, `tremor.py`, `aware.py:POISE`)
- `Tranquil.feel` averages two head-mounted ear positions over `SLOW` samples, computes finite-difference acceleration and angular velocity, and updates asymmetric EMA states `calm` / `quiet`.
- `Crouch.watch` linearly blends a **precomputed static IK crouch offset** (solved once via 25 Gauss-Newton iterations at the creature's initial standing pose) into `target = stand + scale["crouch"] * amount * change`.
- `Tranquil.watch` scales joint impedance `tension = max(0.05, 1 - slack + core_brace + local_yield_brace)` propagating geometrically (`FADE^hops`) across the skeleton graph, and `Tranquil.want()` rescales `want` about `target + swing["away"]` to preserve intended torque.
- `POISE` computes `adrift` (pose indifference) and writes `want[pin] = setpoint[pin] + (free * (q[pin] - setpoint[pin]) + sway[pin]) / firm[pin]`.
- `Tremor` injects 1–12 Hz band-passed motor-unit noise (`1.8%` CoV normal, `5.4%` tired, plus a 5 Hz resonant pole for severe) directly into `want` as unobserved `shaking`.

### 3.7 Body-Shaped GNN (`nerves.py`, `mindful.py`, `practise.py`, `winners.py`)
- **Topology:** `NODES = 73` (`node 0` = brain, `nodes 1..72` = joints), `FEATURES = 72` (`25` joint features + `47` brain features), `HIDDEN = 48`, `ASKED = 8`, **total trainable weights = `52,608`**.
- **Wiring (`nerves.lines`):** Precomputed static creature-specific matrices: `near` (1-hop parent/child, row-normalized), `up` (transitive descendants with decay `0.8^d`, row-normalized), `down` (transitive ancestors with decay `0.8^d`, row-normalized).
- **Forward pass:** 3 rounds of gated residual message passing:
  $$s^{(k)} = \tanh(e^{(k)} S_k) \odot \tanh(e^{(k)} G_k), \qquad e^{(k+1)} = e^{(k)} + \tanh\!\big(\text{near}\,s^{(k)} N_k + \text{up}\,s^{(k)} U_k + \text{down}\,s^{(k)} D_k + e^{(k)} I_k\big) W_k$$
  Outputs `effort = sinh(out[effort] * scale) * peak / stiffness` every `EVERY = 8` ticks (`30 Hz`).
- **Training pipeline:**
  1. **Pretraining (`nerves.Lessons`):** Supervised prediction of future joint motion, pain, balance, and law efforts at `SOON = 3` (`100 ms`) and `LATER = 9` (`300 ms`) on `record.py` rollouts.
  2. **Online DAgger (`practise.py`):** 4 rounds × 32 rollouts blending `heard` from `0 → 1`, regressing onto the analytical laws' `taught` labels (`4×` weight on `effort`).
  3. **Past-the-teacher ES (`winners.py`):** 12 rounds of antithetic ES (`8` mirror pairs × `8` shoves) **perturbing exclusively the 48 scalars of `O[:, EFFORT]`** against `merit = uptime - 0.1 * mean_pain_ratio`.

---

## 4. Detailed Critical Analysis: 7 Structural Failure Modes

### Failure Mode 1 — The `sway[]` Angle-Offset Bus Causes Unarbitrated Cross-Talk & Impedance Distortion
- **Mechanism:** Five independent controllers (`owe`, `Calm`, `Swing`, `carry:shift`, `carry`) convert desired torques into angle offsets $\Delta q = \tau / K$ and sum into `sway[]`.
- **Concrete bugs & contradictions in code:**
  1. **Pre-summation clipping (`live.py:251`):** `owe` clips `sway[motor]` to `±0.7 rad` *before* `Calm`, `Swing`, and `carry` add onto `sway`. Total commanded torque has no shared budget and can exceed both motor peak and friction limits without coordinated redistribution.
  2. **Nonlinear impedance cross-talk (`aware.py:451` & `tranquil.py:130`):** `POISE` divides `(free*(q - setpoint) + sway)` by `firm` (so landing brace *attenuates* kinematic IK offsets from `carry` and upright posture errors from `owe` while keeping pure feedforward torques roughly constant). Immediately afterward, `Tranquil.want()` divides `(want - pose)` by `tension` *and* `drives` multiplies `stiffness` by `tension * firm` — coupling pose indifference, stepping IK, counterweight return, and static righting in a tangled sequence of order-dependent rescalings.
  3. **Foot-lift tug-of-war (`live.py:181-185` vs. `aware.py:432`):** `SHARE` includes every contact point with `spots_y < ground + 0.012 * tall` in the support polygon (`inside = 1`) **without checking whether `stride[1]` or `shift[1]` is actively lifting that foot**. During the first 12 mm of lift-off, `owe` pushes the lifting foot *down* into the floor while `carry` pulls it *up*. Meanwhile `CARRY` only zeroes `Calm`'s `said[drive]` on the swing leg — leaving `owe`'s downward push and `Swing` active on the same leg pins.

### Failure Mode 2 — Quasi-Static, Zero-Spin Ground Reaction Model (`righting.py`)
- `SHARE` enforces $\sum F_{y,i} = m g$ and aims every ground force strictly through the CoM ($\mathbf{F}_i \parallel \mathbf{x}_{\text{com}} - \mathbf{p}_{\text{bear}}$).
- **Consequences:**
  1. **Zero centroidal angular momentum authority ($\dot{H} = 0$):** `owe` is mathematically forbidden from commanding horizontal ground shear independent of CoP placement or generating yaw/pitch counter-torque through the feet. `counterweight.py` exists largely to patch an authority gap that `righting.py` artificially closed.
  2. **Violation during vertical motion:** During crouching (`Crouch`), falling, or loaded push-off (`KICK`), actual vertical GRF diverges substantially from $m g$, causing `owe` to mis-estimate every stance leg's gravity-compensation torque.
  3. **No friction-cone enforcement in `share`:** When the capture point lies outside the support hull, `lean = (com - bear) / rise` can exceed the contact solver's Coulomb cone ($\mu = 0.9$), asking stance legs for shear forces that immediately break traction and cause foot slip.

### Failure Mode 3 — Purely Kinematic Stepping IK + Destructive `stand[pin]` Overwrite (`aware.py`)
- **Unmodeled swing-leg dynamics:** `LEG` → `REACH_` → `CARRY` solves a 6×6 kinematic Jacobian pseudoinverse. It ignores leg inertia and the **floating-base reaction wrench** induced by accelerating a heavy leg rapidly (particularly destabilizing on quadrupeds and heavy walking machines).
- **Permanent resting-pose ratcheting (`aware.py:PLAN`):**
  ```python
  stays = 1.0 if leg > 0.5 and (leg == foot or foot_now[leg * 4 + 3] > 0.5) else 0.0
  stays = stays * lands
  target[pin] = q[pin] if stays > 0.5 else target[pin]
  setpoint[pin] = q[pin] if stays > 0.5 else setpoint[pin]
  stand[pin] = q[pin] if stays > 0.5 else stand[pin]
  ```
  Every touchdown permanently overwrites `stand[pin]` with the transient joint angles `q[pin]` of both the landing leg *and* every stance leg.
  - **Consequences:** (a) Across multiple shoves, creatures permanently accumulate crooked knees and splayed ankles because no mechanism ever restores a canonical standing posture over the new foot placements; (b) `Crouch.found()` computes `offsets()` **once** at initial rest — after the first step mutates `stand`, `stand + crouch_change` no longer preserves foot-ground contact or CoM alignment.

### Failure Mode 4 — 30 Hz Zero-Order-Hold Phase Wall & Split-Brain Plant Under `nerves.Mind`
- **Nyquist / phase-lag failure:** `Mind` updates every `EVERY = 8` physics ticks (`33.3 ms` ZOH at 1 m height, plus 1-sample finite-difference lag on `ears` and `rates`). At `15 Hz`, a `33.3 ms` hold produces **180° of pure phase lag** — turning damping into positive feedback. A 30 Hz policy is physically incapable of replacing `Calm`'s 7.5–30 Hz resonance cancellation.
- **Hidden analytical plant mutation (`live.py:520-538`):** When `Mind` is active, it overwrites `sway[]` at `poise`, discarding `owe`, `Calm`, `Swing`, and `carry`. **However, `plan` (touchdown pose overwrite), `foot_brace` (`firm`/`soak`), `Crouch`, and `Tranquil` remain active underneath it**, silently rewriting `target`, `setpoint`, `stand`, `stiffness`, and `damping` every 120 Hz tick while the network sees only 30 Hz snapshots.

### Failure Mode 5 — `winners.py` Freezes 99.91% of the GNN (`48 / 52,608` Parameters)
- Direct inspection of `weights/balancing/person-nerves.npz` vs. `weights/balancing/person-winners.npz` confirms:
  - Total GNN parameters: **`52,608`**
  - Tensors modified by `winners.py`: **ONLY `O`** (`||ΔO||_2 = 1.0275`), specifically the single 48-element column `O[:, EFFORT]` (**`0.091%`** of network weights). Every message-passing weight (`E, S1..W3`) is bit-for-bit frozen from DAgger imitation (`practise.py`).
- As `winners.py`'s own docstring records, supervised re-imitation of winning trajectories suffered catastrophic forgetting (*"It forgot its balance faster than it learned theirs"*). Restricting ES to a 48-dim linear readout stabilizes updates, but makes it structurally impossible for the network to learn genuinely new multi-joint coordination or predictive stepping policies absent from the frozen teacher-aligned latent features.

### Failure Mode 6 — Cold-Started FISTA Contact Solver + Hard Top-20 Sorting Discontinuity
- Every 2 ticks (`120 Hz`), `choose` performs a hard top-20 height sort over 40 contact candidates, while `law.py` initializes `push = 0` from scratch on every single 240 Hz substep for 60 fixed FISTA rounds using a conservative global Gershgorin step `pace = 1 / max_i sum_j |a_ij|`.
- On multi-foot heavy morphologies (horse, elephant, insects) with 12–20 active contacts, 60 cold-started global-step iterations under-converge tangential friction and normal load sharing. Resulting tick-to-tick `contact_n` chatter creates artificial impact-pain spikes in `hurt` and injects broadband aliasing into `Calm`'s 32-sample FFT window.

### Failure Mode 7 — Star-Topology Information Dilution in `nerves.py`
- `lines(parent)` defines `up` and `down` as dense row-normalized ancestor/descendant matrices decaying as `0.8^d`.
- On a 72-joint humanoid, distal foot signals (`d ≈ 4–5`) arrive at the brain (`node 0`) attenuated (`0.8^5 = 0.33`) and diluted across dozens of closer spine, torso, and finger joints. Cross-limb coordination (e.g., left ankle load → right shoulder counterweight) must squeeze through a **single 48-dimensional bottleneck at `node 0`** across 2 message-passing rounds.

---

## 5. Empirical Evidence From Shipped Evolved & Trained Weights

Inspecting the actual `.npz` weight files shipped on `remotes/origin/claude/magical-maxwell-t5njdi` directly corroborates the architectural diagnosis above:

### 5.1 Evolved Score & 4-Channel Pain Tradeoffs (`evolve.py` Outputs)
*(Pain vector columns: `[impact, overextended, overexerted, jerked]`)*

| Weight File | Score (Built → Evolved) | Down Time (Built → Evolved) | Damage Built `[imp, ext, exrt, jerk]` | Damage Evolved `[imp, ext, exrt, jerk]` | Observed Effect |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `balancing/person.npz` | `2.075 → 1.905` (`-8.2%`) | `35.8% → 32.3%` | `[0.183, 0.099, 22.82, 275.88]` | `[0.219, 0.136, 30.15, 167.54]` | Cut jerk `-39%`, but **increased** impact `+20%`, overext `+37%`, exertion `+32%`. |
| `balancing/hen.npz` | `1.031 → 0.760` (`-26.3%`) | `1.0% → 1.1%` | `[0.023, 0.015, 20.33, 16.46]` | `[0.018, 0.008, 19.90, 4.95]` | Cut jerk **`-70%`** primarily by turning off all 5 auxiliary laws. |
| `falling/person.npz` | `1.000 → 0.846` (`-15.4%`) | `79.8% → 87.3%` | `[0.378, 0.147, 35.30, 490.95]` | `[0.358, 0.229, 48.39, 111.50]` | Cut jerk `-77%` while overext rose `+55%` and fall time rose `+7.5 pp`. |
| `falling/hen.npz` | `1.000 → 0.697` (`-30.3%`) | `65.7% → 63.4%` | `[0.382, 0.961, 37.93, 232.74]` | `[0.307, 0.891, 39.15, 63.92]` | Cut jerk `-73%` and impact `-20%`. |

### 5.2 Top Evolved Parameter Multipliers (Evolution Voting Against the Stacked Laws)

| **`balancing/person.npz`** | Multiplier | **`balancing/hen.npz`** | Multiplier |
| :--- | :---: | :--- | :---: |
| `catch edge` (delays catch step!) | **`×3.866`** | `lets go` (at `-3.0` clamp floor!) | **`×0.050`** |
| `slack trunk` | **`×0.269`** | `braces` (nearly off) | **`×0.059`** |
| `settle trunk` | **`×0.367`** | `shifts` (nearly off) | **`×0.062`** |
| `swing limbs` | **`×0.372`** | `crouches` (nearly off) | **`×0.067`** |
| `shift lift` | **`×0.411`** | `steps` (nearly off) | **`×0.075`** |
| `indifference limbs` | **`×0.416`** | `shift soak` | `×0.403` |
| `balance trunk` (core righting UP) | **`×2.271`** | `catch lift` | `×2.330` |
| `shift edge` (delays shift step!) | **`×2.236`** | `settle trunk` | `×2.112` |
| `settle legs` | **`×0.476`** | `catch rests` | `×2.002` |
| `crouches` | **`×0.547`** | `crouch trunk` | `×0.543` |

**Interpretation:** When evaluated end-to-end on real physics, the evolutionary optimizer independently discovered that the uncoordinated additive laws (`settle`, `swing`, `crouch`, `slack`, `braces`, `shift`/`catch` stepping) generate massive self-inflicted **jerk** (`275.9` on person, `16.46` on hen) and premature stepping instability. On the hen, turning all five auxiliary laws almost completely OFF (`×0.05–0.075`) was the single highest-leverage improvement available; on the person, suppressing stepping (`catch edge ×3.87`, `shift edge ×2.24`), cutting settling/swinging/crouching in half, and boosting core trunk balance (`×2.27`) produced almost all of the gain.

---

## 6. Proposed Target Architecture & Concrete Redesign Roadmap

To unlock genuinely agile, low-jerk, multi-step recovery across all morphologies without fighting the physics plant, replace the `sway[]` superposition stack with a **rate-matched, torque/contact-unified hierarchy**:

```mermaid
flowchart TD
    subgraph PLANNER["Strategic Layer — 30 Hz (GNN or Analytical Planner)"]
        GNN2["nerves GNN + LoRA Adapters (All 3 MPNN Layers): Outputs Footstep Targets, CoM Height/Offset, Momentum Bias & Residual Torque"]
        STEP2["Non-Destructive Footstep Planner: World-Anchored Foot Targets (Never Overwrites stand[])"]
    end

    subgraph WBC["Unified Whole-Body Controller — 120 Hz (Single Compiled LLVM/WASM Solve)"]
        CENT["Centroidal Momentum + Contact Force QP: Solves F_i in Friction Cone (Supports sum(Fy) != mg, H_dot != 0, Excludes Lifting Feet)"]
        IDYN["Task-Space Inverse Dynamics: Unified Balance + Counterweight + Dynamic Swing-Leg Reaction -> tau_ff[] + q_des[]"]
        CALM2["High-Rate Narrowband Settler (Calm): Feeds Separate Damping Torque tau_settle[]"]
        CENT --> IDYN
    end

    subgraph PLANT2["Physics Plant — 240 Hz (law.py / native.py)"]
        DRV2["Explicit Torque + Impedance Interface: tau = tau_ff + tau_settle + K*(q_des - q) - D*qd (Clamped to Motor Envelope)"]
        CONT2["Warm-Started Contact Solver: Carries every_impulse[A, 3] Across Substeps (Per-Contact PGS / Preconditioned FISTA)"]
        DRV2 --> CONT2
    end

    GNN2 -->|"footstep, height, H_dot_ref, tau_res"| CENT
    STEP2 -->|"swing foot mask + trajectory"| CENT
    STEP2 -->|"dynamic swing task"| IDYN
    IDYN -->|"tau_ff[], q_des[]"| DRV2
    CALM2 -->|"tau_settle[]"| DRV2
    CONT2 -->|"q, v, warm impulses, contacts"| WBC
    CONT2 -->|"state + pain"| PLANNER
```

### Five High-Leverage Upgrades (Ordered by Impact)

1. **Separate Feedforward Torque (`tau_ff[]`) from Kinematic Reference (`q_des[]`) and Impedance (`K, D`):**
   - Pass `tau_ff[pin]` explicitly into `drives` alongside `(q_des, K, D)` instead of encoding torques as `sway = tau / K`.
   - Eliminates the `poise / firm` vs. `Tranquil / tension` nonlinear corruption of kinematic vs. torque commands immediately.

2. **Unify `righting` + `counterweight` + `stepping` into One Centroidal Momentum / Contact-Force Solver:**
   - Extend `SHARE` (which already runs 40 rounds of compiled projected gradient) to solve 3D ground forces $\mathbf{F}_i = (F_{x,i}, F_{y,i}, F_{z,i})$ directly inside each contact's Coulomb cone $\|F_{t,i}\| \le \mu F_{n,i},\, F_{n,i} \ge 0$, tracking desired net linear force $\mathbf{F}_{\text{des}}$ (allowing $\sum F_y \ne m g$ during crouch/kick/fall) AND centroidal angular momentum rate $\dot{\mathbf{H}}_{\text{des}}$ (unifying righting and counterweights!).
   - **Explicitly exclude any foot commanded to lift** (`foot == stride[1]` or `foot == shift[1]`) from the support mask `inside` as soon as push-off finishes, ending the lift-off tug-of-war.

3. **Eliminate Destructive `stand[pin]` Overwrites in `PLAN`:**
   - Never overwrite `stand[pin]` with transient touchdown `q[pin]`. Maintain a canonical neutral standing posture plus **world-anchored stance foot targets**, solving nominal leg angles smoothly over the updated support polygon so `Crouch` and multi-shove recovery remain geometrically consistent.

4. **Warm-Start Contact Impulses Across 240 Hz Substeps (`choose` + `law.py`):**
   - Store `every_impulse[A, 3]` on all 40 candidate contact points and seed `contact`'s `push` from the previous substep's impulses (scaling down slightly on contact loss). This reduces contact chatter, cuts FISTA rounds needed (`60 → 20–30`), and cleans up false high-frequency spikes in `hurt` and `Calm`.

5. **Rate-Matched Residual Neural Control + Unlock Representation Learning:**
   - Keep `Calm` (120 Hz) and `drives` (240 Hz) in the fast loop; let the 30 Hz `nerves` GNN output **strategic targets or residual feedforward torques** rather than wiping out 120 Hz vibration damping over a 33 ms hold, and explicitly disable conflicting `Crouch`/`Tranquil` mutations when the policy controls impedance.
   - Replace `winners.py`'s 48-parameter linear-head-only ES with **rank-2/rank-4 LoRA adapters across all 3 MPNN layers (`N, U, D, W`)** (comparable ~200–400 parameter ES budget, full representational plasticity), or differentiate directly through a short-horizon (`4–16` tick) rollout of compiled `law.py` via **Turing's `compile_native_graph_reverse` VJP** to train all `52,608` parameters with exact analytical gradients.
