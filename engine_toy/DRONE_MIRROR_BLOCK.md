# Five-band survey head

The Diagram Tuner uses the installed machine graph. In Assembly, choose an optical
distance of at least 75 mm, enable the case, scanner, finder and wheels, choose
the front cassette and mirror feed, then use **Fit lens and expose**. Every
refit binds the parts and the optical trace to one drawing. Use Scanner for the
close view. The thermal animation uses the samples that reached the curved
witness. The current preview is marked until the full 85,000-launch matrix is ready.

## What moves

Positive Z is the pickoff side in the shaft frame. A centred plate feeds both
sides simultaneously. Moving the slide by +6.1 mm clears the incident beam for
the through fold. At −6.1 mm the adjacent first-surface mirror feeds the
pickoff fold. The bare dielectric plate does not divide power equally. Opposed
brass shoes compensate carriage travel. Balance weights are cut at the reference
pose and do not change on a refit.

| Front detent | Pickoff | Through |
|---|---|---|
| 0° | service wheel | service wheel |
| −45° | near | far |
| 135° | far | near |

The two scan mirrors remain on the feed side of the index bearing. The IR
cartridge, finder pair, reticle projectors, wheel drives and auxiliary glass
move with the front cassette. The accessible detents describe seated poses.
The mechanism is not a verified high-speed transition controller. Close both
laser gates before changing the index. The IR eye has opposed leaves and both
scientific finders have their own gates. The five phase reference paths are
upstream of these gates.

**Internal outlines** projects selected fitted part profiles over the exposure.
The profiles include hidden parts at other depths. **Enlarge head** magnifies
the same film without restarting exposure. The sample pitch remains unchanged.

Initial IR shutter guides clipped 28 of 1,024 axial pupil samples at each
auxiliary lens. Clocking both guides by 8° clears all 1,024 samples with the
blades parked. Closing all gates blocks every sample in each of the three
detents. The shield alone intercepts one outer sample at each of the four
off-axis test pupils. Its 80-sided holes have a smaller apothem than their
nominal radius. These measurements cover axial packets, not an oblique field.

## Measurements and their limits

On 2027-01-01 the native volume marcher sampled each manufactured auxiliary lens
at 1,024 collimated pupil points per wavelength. At 532 nm, 930 direct two-face
flights on each lens gave 7.994 mm and 999.284 mm best axial focus measured from
the curved vertex. The full train has a different incident wavefront. Refit and
measure each detent, wavelength, scan angle and cap before using it for ranging.

The first indexed head before the guide correction recorded 35 hits in 12,800
launches and 220 hits in 85,600 launches. The corrected shielded head has a
separate bake. At 100 mm unfolded distance its preview recorded 36
witness endpoints from 12,800 launches, two pickoff and 34 through. Only
the UV and red pickoff lines reached this sample. Do not infer a branch transfer function
from those sparse counts. At a specified absorbed dose of 100 µJ in 80 ms, the
2.5× stretched, 32 µm game elastomer shell reached a peak rise of 58.585 mK.
After 250 ms of isolated diffusion the peak rise was 57.775 mK. Neither the
dose nor failure threshold is inferred from colour. The knot is fixture geometry.

Optional witness-calibration.json in the bench directory is keyed by sample.
A spectra list uses nm, R and T for measured hemispherical reflection and
transmission. The heat solver uses spectral weights only if all illuminated
bands are known. A failure record needs material, stretch, rest_wall_m,
temperature_k, dwell_s and source. The indicator reports a sustained crossing
at a common site, never simulated tearing or a safety rating.

## Sensor card and mirror fitting

Choose **Sensor card** for the flat 42 mm active square. At a nominal
100 mm unfolded setting, the face is at X = 91 mm in the projector frame.
The diagram, hardware outlines and calipers use a single square film inside
the wide viewport. Changing the viewport clips the film and keeps its
projection intact. Compare the sensor face and the two scanner pivots when
checking alignment.

In **Mirror carriage**, check only the variables that may move. Common travel
translates both shoes together. Separation changes their spacing symmetrically.
Each shoe has 0.5 mm travel in either direction. The four angular trims share
the scanner's physical limits with the commanded scan. **Mark setting** uses
the distance dial on the reticle projectors. It does not read a measured
range. The geometric fit checks chief-ray aim and clearance at the face.
The full trace must still verify illuminated spot size, clearance and power.

The stripe fit changes the count and width of aluminium lands on the plate.
It estimates a split from incident ray footprints and a uniform-fill check.
Use a fresh exposure to measure delivery. A 52-land, 31 µm trial at 100 mm
recorded 11 pickoff and 24 through arrivals in 12,800 launches. The recorded
power divided 38.1% to 61.9%. That small sample does not establish equal
delivery, nor does a clear slider imply lossless transmission. The fitted
50-land, 42 µm candidate still needs its own independent measurement.

## Electrical boundary

The flat cap carries a single insulated open copper turn. Each lead has a
removable contact, a rotating conductor, a continuous track and two separate
fixed brush returns to drive.bus. No battery is tied to either terminal.
The rear electrophorus occupies the annular shoulder of the roll assembly.
Sixteen isolated sectors pass a chassis shoe over a positively poled film
and then an isolated collector. A removable strap connects the collector
to A. Leave the external harness open in that configuration. Inductive drive
requires removing the strap and supplying a complete external circuit.

The head roll joint provides the mechanical pose. No second spin motor is
assumed. The contact inspection uses the actual pad and brush positions.
The Faraday F15.26 and F15.27 single-sector test requires effective induced
density and lifted capacitance. Chassis charge changes with the opposite sign.
A full motor, leakage, contact resistance, brush bounce, transient capacitance,
charge sharing and load torque solve is outstanding. No charging rate or
power transfer has been demonstrated.

The Faraday bench projects F16.1 onto actual light paths through the flat
window and integrates F19.22 with float64 kernels. The output is a Jones
rotation per transmitted ray. A stationary electrostatic charge makes no
magnetic contribution. Only charge actually co-moving with the ring enters
the rotation term. Loop current is an independent test input. The model
isolates the front turn and excludes the rest of the harness, motor field,
mechanical stress, electric-field birefringence and coating changes.
Silica data use [bulk measurements](https://www.nature.com/articles/srep01170/tables/2)
and an explicitly approximate [silica fibre fit](https://doi.org/10.1364/AO.35.000922)
above 632 nm.

## Outstanding qualifications

* Check shutter leakage and park clearance through the complete swept volume.
  Verify selector motion, motor current and residual balance in every pose.
* Calibrate the splitter coating, both return gains, polarization, ghost paths,
  pointing, and phase against the mounted window. Test the finder pair and
  QR or dot disparity on actual detector readouts.
* Couple component temperatures to optical expansion and stress. Obtain
  spectral and material references before drawing conclusions about limits.
  Neither the window nor the housing has had impact qualification.
* Prove the six installed heads against measured scenes before interpreting
  a scan as a calibrated survey. Preserve the separate single-feed reference
  experiment for comparison.

