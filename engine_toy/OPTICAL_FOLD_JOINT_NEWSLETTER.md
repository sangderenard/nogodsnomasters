# A mirror that follows a moving joint

On the Dark Studio Light Table, I wanted to turn a green survey beam through a mechanical joint while keeping the next instrument lined up. The inlet needs to rotate the plane of the bend. The outlet needs to turn independently so the camera or tube it carries can stay upright. Either end should be able to catch and hold its angle.

The mirror belongs at the intersection of the two optical axes. Its normal bisects the angle between the axes pointing out from the joint. Change the beam's bend by 20° and the mirror turns 10°. Two equal-length links hinge from corresponding points on the barrels. Their common pin slides along the mirror carrier's rail, holding the carrier on the bisector as the hinge angle changes. I wired the stock green laser through the table programmer and used the existing electrical time-stepper for the switch-on check. Loads, friction, backlash, and wear are still open work.

![The actual 75° prototype mesh rendered in Studio](examples/optical-fold-joint-assets/joint-075-phong.png)

## Where the light went

I set the hinge to seven angles and moved the same receptor face to 120 mm beyond the outlet at every angle. The card always faced the outlet. The native tracer launched 3,232 rays per pose. At 45° no rays reached the card. At 55° the card received 58.58% of the launched power. Every sampled angle from 65° to 120° landed between 92.58% and 92.63%.

That was the interesting result. The centered ray obeyed the half-angle law at every pose, while the full beam fell off sharply at the shallow settings. The ray records show a first reflection in the expected direction and an additional short-path termination in the shallow poses. The surface responsible still needs to be identified. In a separate trial, a linkage pin reached into the beam and cut the good-angle throughput in half. Seating the pins against the outside of the journals restored it. I would use the measured transmission, together with a finer sweep across that transition, to set the bench's optical travel limits.

![Native ray accumulation at 45°, 55°, 65°, 75°, 90°, 105° and 120°](examples/optical-fold-joint-assets/ray-sweep.png)

[Throughput and spot size by bend angle](examples/optical-fold-joint-assets/throughput.png)

## Inspect the prototype

The joint is `optical-fold-joint` in the Light Table inventory. Its bench scene is [optical-fold-joint.json](examples/optical-fold-joint.json). Load it into the desk's saved tables and select `fold` in the tuner. The bend and collar sliders use the same joint API as the rail stages. The catch controls hold each collar's clocking separately.

The repository folder **`engine_toy/examples/optical-fold-joint-assets/`** contains the inspectable binaries. Start with [joint-075.mesh.npz](examples/optical-fold-joint-assets/joint-075.mesh.npz) for the real triangles and normals, and [joint-075.machine.json](examples/optical-fold-joint-assets/joint-075.machine.json) for the rigid pieces and joint declarations. The seven `card-*.npz` files contain positions, powers, wavelengths, and the native ray phase and complex samples. Those phases are solver records; the bench has no reference arm to establish absolute phase. The per-angle images are `rays-045.png` through `rays-120.png`, at the angles listed above.

[Numerical sweep](examples/optical-fold-joint-sweep.json) · [Measurement script](examples/measure_optical_fold_joint.py) · [Telemetry drone and prototype handoff](TELEMETRY_DRONE_HANDOFF.md)
