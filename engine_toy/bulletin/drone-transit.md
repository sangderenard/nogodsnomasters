# Survey drone • docking, workshop and station transit

Design and bench record, 31 December 2026. The three fixtures represent the same spacecraft in different configurations. The station installation is pending.

## What can turn

The upper annulus carries the two braking thrusters. The four main engines stay on the fixed lower race, inside the grasper carriage. The equatorial attitude jets remain independent. The outer arm rail indexes to the four horizontal camera directions. Its sweep includes the links, jaws and hinge axes. These are assembly poses. A powered rotating joint still needs its own travel controls.

The mesh sweep over all azimuths gives 7.122 mm from the track to a lift mount, 17.307 mm from arms to the nearest engine bell and 10.700 mm to the landing gear. Clearance to a two-car stack is 104.7 mm. The 33.269 mm flare clearance uses a screening cone. It cannot certify plume heating or gas impingement.

The polar hub carries the clamps, plug and pneumatic line on a common rotor. The drone can change heading relative to a dock or train. Three latch pairs align the flanges. Each car passes the electrical contacts and pneumatic line on to the next. The cold relief jets respond to ring loads. The stand inhibits ignition, as does an inconsistent connection reading. Continuous rotation, battery charge flow and complete interlock wiring still need live tests.

## Work sites

* The product fixture in `drone_studio.fixture` accepts a stand, a train, a swivel pose, arm indexing and interchangeable receivers. The two-car photograph uses the same docking geometry as the bench.
* `drone_service.open_station` places the hatch, flight card and open body on the diagnostic worktop. It keeps the contact records. Only four contacts on the fitted power header were exposed in this run. The lifted electronics carousel is a separate workpiece. Its fit inside the hull remains open.
* `drone_orbit.flight_article` prepares the free body for the existing MachineCraft solver. It selects one of three pressure bottles and supplies ten physical outlets. There is no flight computer in this test. The owner retains the controller design.

## Inside the station

The reference is the external portal graph at e9bc483. A line seen from orbit becomes a walkable passage at close range. Keep the station curve in double precision, carry a transverse frame along it and subtract the local origin before handing vertices to the renderer. Scale only the station. Every dimension below is a trial design parameter or a measurement of the posed meshes.

| Straight section | Size |
| --- | ---: |
| Exterior scale | 64× |
| Station radius | 3,072 m |
| Outside diameter of passage | 5.76 m |
| Clear diameter inside structural wall | 5.40 m |
| Walking deck width | 3.837 m |
| Standing mesh height | 1.743 m |
| Clear bore of each one-way Lexan guide | 1.760 m |
| Trial polycarbonate wall | 20 mm |
| Unladen drone envelope over all attitudes | 1.258 m |
| Radial clearance when centered | 251 mm |
| Nearest guide to centered standing mesh | 162 mm |

The two bores run in opposite directions. The crew deck is outside both. Keep cargo trains out until a swept envelope includes the actual coupler angles and bend radii. A standing person fits in the straight study. Walking, arm reach, maintenance access, pressure loading, fire safety, containment and recovery need their own checks.

## High-speed operation

Launch and recover in dedicated bays. Admit a vehicle only when a downstream stopping zone is clear. A vehicle coasts between stations. Opposed wall readings estimate lateral offset and its rate. Side jets arrest drift with short pulses. An optical rangefinder looking through a clear tube can lock onto the wrong surface. Use surveyed fiducial bands or an independent wall measurement and verify their returns first. Loss of a reading must never grant a clear lane.

For a curve of radius R, speed v demands lateral acceleration v²/R before correcting any drift. Reserve thrust for disturbances. Budget stopping distance for controller latency, valve slew and the actual braking force at current mass. Check the gas needed to stop before entry. Reduced pressure can lower drag. A narrow pressurized passage may instead cause large piston losses and reflected jets.

The prototype mass model gives 9.166 kg dry and 0.590 g of air in the selected bottle. At 70 s specific impulse, the ideal rocket equation allows only about 0.044 m/s of velocity change. This is a trim experiment. High-speed service needs an external launcher and catcher or a different propulsion budget. Hold exterior triangle collision and pressure feedback for a later station pass.

The available station checkout described the outer paths. No usable starting platform or interior level was located. No station level, running house or Holodeck was changed.

[Section and clearance drawing](../../../verification/drone-studio/docking/traffic.png) · [Train on the rotary dock](../../../verification/drone-studio/docking/train-phong.png) · [Measured section](../../../verification/drone-studio/docking/traffic.json)

