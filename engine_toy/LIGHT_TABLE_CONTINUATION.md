# Light table in Studio: continuation report (2026-12-05)

## 2026-12-06 15:10 UTC beam and landing receipt

The real Studio capture isolates the native atmospheric trail. With the
bench-supplied Machine laser at solved gain 0.97, Studio and Shop rack lights
at zero, and 0.4 m⁻¹ extinction, native T5 job
`e14e9b461fd14be4b3dae77e1d8ee697b09ed80e7d7847e851d4353096d9d23f`
shows a red scattering trail. Its linear RGB sensor exposure sums to
0.0012982315. The same laser and scene in clear air, job
`62c1fc59aa74c2599f00b955240760c262894bd13469ed94a0d807ea2621f6c4`,
is black, with sum 3.5989e-12. Both are actual 128 px Studio native photos.
Local image copies are `engine_toy/artifacts/light-table-native-laser-only.png`
and `engine_toy/artifacts/light-table-native-laser-only-clear-air.png` in the
outer workspace. They demonstrate a visible medium contribution from the
same placed emissive laser; the small baked preview remains grainy.

A separate 128 px pair at 0.4 m⁻¹ with the laser on showed that changing the
Studio rack from 0.20 to 0.05 lowers linear RGB exposure from 9.63454 to
2.46061. The output PNGs look similar because each photo has its own display
white; the raw HDR retains the actual light level. Turning the convenience
pot from 1 to 0 changed the saved laser emitter gain from 0.9713517574 to
6.9694e-6 (the coupled Machine circuit's residual), then restoring it returned
the live solved output to 0.97. The working scene was left at room 0.05,
Shop 0.05, air 0.4 m⁻¹, and laser pot 1.

Current validation: the workspace Machine suite passed 51 tests, Spectral
medium/emitter suite passed 47 tests, and the repaired Turing electrical,
scene, and photo-room suite passed 19 tests with two skips. The Turing and
workspace integration reviews landed at heads `2053393c` and `83950ad8`.
Spectral review `f224b427` was approved but had not landed at this receipt.
A follow-up Turing review `2c0874d1` adds the four atmosphere/haze fields
to the detached Studio lighting schema and refreshes the captured emitter
test fixture against the current Spectral catalogue. It also updates the
furniture photo test to measure camera distance from its actual target and
account for physical back narrowing at close focus. The historical
pre-extraction scene hash remains pinned and currently fails; no unmeasured
hash replacement was made.

## 2026-12-06 integration receipt (latest)

The light-table electrical route now uses the existing MachineSim graph. The bench
supply feeds the stage programmer; its channel outputs reach placed lasers by
relaxed, length-measured copper cables. A placed convenience pot connects by a
three-conductor Machine cable and trims a selected channel. The same solved
laser gain drives the emissive material row, Phong ribbon, and native photo
emitter for each exposure tick. The workspace branch at `dcd8734d54f23384e8ae61ca7734fccf786ef36c`
has an accepted review. Turing head `2053393c5963a47f6e97d89c2fd331077bc0fbb9`
and Spectral head `475e386a493c43b78d27a21cfa30c6b5412f6aec`
are in paired reviews `da2e6fee` and `f224b427`, still waiting at this
receipt. Do not treat these review branches as landed code.

The live isolated Studio scene at `http://127.0.0.1:8772/marble_studio.html`
places one 633 nm laser on the table, a bench supply, and a convenience pot.
The Machine circuit solved a 0.97 laser gain. The Phong Orbit view shows its
red ribbon crossing the table. Two real native T5 Studio exposures completed:
job `9d505318680cd4437cc9dcae27adc248b701ae02935c3d5304c1a8932170c051`
used 3.0 m⁻¹ air extinction and job
`cd3a57a301399316d8393a593ea463f93e56d5f1c77f3ab75b2401cf73b630b9`
used 0.4 m⁻¹, 0.5 s and five substeps. The latter's 128 px preview is
`engine_toy/artifacts/light-table-native-atmosphere-balanced.png` in the
local outer workspace. Both jobs prove native emitter and medium admission;
their previews remain noisy and are not presentation-quality beam pictures.
An earlier controlled 8×8 native test measured lower radiance with absorbing
air and a changed radiance under scattering; zero air gave identical pixels.

Focused verification: 15 Turing scene/electrical/export tests and 24 Spectral
medium tests passed; the Studio electrical, scene-engine-auto, material-engine,
sheet-thickness, and photo-room JavaScript checks passed. The legacy Studio
lighting check reaches an unrelated pre-existing height-display assertion
(1.991 versus 1.987687). The broad Python photo suite has two environment
failures because those tests assume sibling source checkouts; the focused
native T5 Studio-admission test passes. Review and the quality of a resolved
native beam image remain open.

## 2026-12-06 MachineSim programmer circuit continuation

The existing `light_table_cabling.laser_lead` now composes with a placed bench
supply, fixed stage programmer and individually placed laser modules through
`light_table_scene.compose_programmed_lasers`. The resulting single Machine
graph contains a bench-feed cable and one programmer-output cable per channel.
Each cable retains its terminal `connected_to` identities, relaxed route,
measured copper length and two electrical conductor resistance records; moving
a laser changes that length. `programmed_drive_circuit` reads those conductor
records into one coupled `CircuitGraph`: the supply lead is shared, and each
channel has a switched/current-regulated DC equivalent controlled by its pot
fraction. `programmed_state_at_tick` accepts the current placements and pot positions
on every Studio exposure tick, rebuilds moved cable lengths and solves the
coupled DC network using the existing circuit solver; it writes each resulting
gain to its corresponding placed laser in the returned Machine graph.
`run_programmed_table` uses the existing dt runner for short electrical
transients. Focused Machine topology, DC, moving-tick and dt tests pass.

Turing review `a4a1c91e` now connects the browser's placed optics profile to
that Machine graph through a bounded Studio electrical route. Its Phong view
and native photo both scale the same emissive material rows with the solved
gain; the ray photo also scales the named emitter profile at every exposure
tick. A held placement reuses its solved state, while a moved laser or changed
pot causes a new cable and circuit solve. The Phong ribbon reads that same
emissive material row. The Studio revision also selects the actual routed
Machine cable mesh for Phong and native photo geometry; it reuses a compiled
cable graph while only the pot changes. The laser control shows its requested
drive fraction and the current solved output. These Studio changes are under
review, so this is a branch integration receipt rather than a landed runtime
result. The follow-on branch adds a placed convenience-pot Machine with
reference, wiper and return contacts. Its three-conductor cable uses
MachineSim's relaxed route, measured length, terminal connections and copper
resistance. The programmer senses its wiper through the existing circuit
solver and multiplies that remote trim by the laser's own requested drive.
Turing's Optics station can assign one remote pot to a placed laser and adjust
it on the table; the Studio electrical route includes the pot and its Machine
cable mesh. Focused Python circuit and JavaScript exposure-frame checks pass.
These changes await separate workspace and Turing reviews.

## 2026-12-06 lighting and atmospheric-trail direction (Codex)

### Marble Studio walking view and ribbon state, 2026-12-06

Turing `e0a4c341336c9bae128da7ece00f62e3537e6c94` connects the existing
Living Map walking controller to Marble Studio's visual preview, room camera,
and collision boxes built from the room walls and current table, programmer,
gobo and optics parts. The Studio checkbox is under **Marble size & physical
properties**. The browser check moved the player 1.03 m sideways and then
forward to Z 0.86 m, where its 0.25 m collision radius stopped at the table.
The present player has horizontal collision and a 1.65 m eye height; vertical
gravity and a native dynamic body are not yet connected. This is a Studio
integration, not the separate Living Data Map demo.

The same commit guards bench-supported optics X/Z inputs before scene rebuild,
so an out-of-bounds laser edit no longer disposes the product-table glass.
It also includes the Living Map controller and the existing WASM shell in the
canonical static export. Focused walking, bench bounds and JavaScript syntax
checks passed; the browser export was loaded and exercised in Marble Studio.
Review `26872c153e1f46ac8286bb9e6b2fac37` is pending.

Turing `38101397938c589e5c6d40249402b46b838a8b12` makes the Phong laser
ribbon pass explicitly two-sided when a preceding pass has face culling on,
then restores the prior culling state. The focused GL-state check passes for
both inherited culling states. Review `3900f71f0c7741d4b14553c70bef2cf9`
is pending. The ribbon remains a decorative Phong visualization. Native T5
currently applies atmospheric absorption along segments (`atmo_abs`) but has
no volume-scattering event or camera in-scattering contribution. Spectral's
existing `ExtinctionGrid` is additional Beer attenuation only; its medium
schema deliberately leaves the scattering/absorption split and phase law
unknown without authored material parameters. These are the native seams to
resolve before claiming a baked diffusion trail.

### Phong laser ribbon receipt, 2026-12-06

Turing commit `bf59477898f1bd7a198ca7ab930761857c76172c` adds a
Phong-only textured ribbon pass along each placed laser emitter's declared
position and direction. It reads the live emission material row: a laser at
zero gain produces no ribbon, and the existing trigger-grid gain affects it.
The Optics station has a saved `Particulate beam ribbons in Phong (%)` slider.
The renderer uses crossed strips with moving grain and edge falloff. It is
intentionally absent from native photo scene packing, where it would be an
invented solid rather than atmospheric in-scattering. The source-to-prism
path beyond the laser's straight emitted axis is still not optically traced
in Phong, and native atmospheric scattering remains unfinished.

`node --check` passed for the changed JS, the focused ribbon Node check
passed, and the canonical web export succeeded. A Chrome preview with a
placed green laser at X=-1, yaw=90 showed a green ribbon crossing the table;
the visibility dial changed from 25% to 100%. A local browser lighting profile
named `Laser ribbons test` retains that scene for the preview on port 8765.
`meowdoku_marble_studio_lighting_check.mjs` still has a later unrelated
height-display assertion failure (1.991 vs 1.987687 to three decimals); its
earlier profile checks passed. Review `ab44808c8c484dcf8cce702ea9ac7228`
was submitted for the new Turing head.

The owner set three priorities: (1) lighting controls that balance laser
experiments against the visible room, (2) atmospheric diffusion trails in
Phong and native ray images, and (3) more realistic MachineSim hardware. The
owner wants the table's laser leads and convenience pots connected electrically
to its stage programmer, with cable relaxation for the visible route. The leads
must be machine electrical cables, not decorative scene lines.
The owner chose the existing bench supply as the 5 V source feeding the
programmer, which then switches and dims each laser.

Further 2026-12-06 progress: the pre-existing `light_table_scene.compose`
and `drive_circuit` already form a real placed Machine electrical graph and
derive laser gain from circuit current through Turing's dt system. `Wire` now
accepts `routing="relaxed"` and sends the sagged route through that graph;
the circuit uses the resulting wire length for copper resistance. The old
tabletop routing remains the default for its existing scenes. The
`stage_programmer` Machine now declares a bench supply input pair, per-laser
output pairs, and three remote-pot contacts per channel, with its case size
matched to Studio's programmer console. The focused light-table suite passed
(41 tests). The programmer's switch/current law and the live Studio scene
binding still need implementation; these new ports are declarations, not an
energized Studio connection.

Studio's asset export now carries that fixed programmer as
`lightTableParts.programmer`, outside the selectable optics pile, with its
Machine mesh and named ports. `test_studio_parts.py` passed (7 tests). A local
exported Studio preview loaded in Chrome; opening the lens controls and moving
both viewer-eye sliders to their upper stops showed 6.00 low-light stops and
25.0% hot pixels. This verifies the controls respond in the page, not yet
their photographic appearance across a calibrated scene.

The owner clarified that Phong is a responsive decorative preview with game
engine ambitions, while native ray images are slower baked renderings. Do not
put decorative Phong beam-ribbon triangles into the native photo as alleged
atmospheric scattering. Spectral's `ExtinctionGrid` applies Beer attenuation
only; its older scalar fog march uses a display weighting and has no measured
directional phase law. The directional forward field records traced travel but
explicitly is not calibrated irradiance. Native in-scattering needs a separately
owned medium coefficient/phase contract and a camera integration, using actual
traced beam paths. Phong may approximate the same authored atmosphere for speed.

Turing `codex/studio-light-table-continuation` commit
`5bbd66b5eb25116d7f44214dc26c2d9576b27eb6` adds two live-view controls:
manual nonlinear low-light range (0-6 stops below middle grey) and the
percentage of white-hot pixels tolerated by the viewer eye (0.1-25%). They
affect the live display, not emitter gain or saved linear HDR. The focused
viewer-eye Node check passed, all changed JS passed `node --check`, and the
canonical web export succeeded. The live browser could not be rechecked:
Computer Use stopped when it could not verify Chrome's URL. A separate shop
fixture control test expects an obsolete eight-fixture limit and a shop bridge
test references an unbound `lightField`; neither failure resulted from this
commit. The owner found the shop fixtures were simply disabled in the saved
profile. The existing fresh-rig initialization already applies source level
400 and continuous exposure later in `marble_studio_lighting.js`; do not add
another early `setState` call.

Relevant existing seams: `light_table_parts.laser_module` already has positive
and negative electrical-contact ports at its rear; `bench_supply` already has
output jacks. `marble_stage_programmer.js` draws the programmer and handles
its keys/faders but has no machine electrical ports. `marble_optics_station.js`
places exported machines and can transform their ports, but currently publishes
only optical emitters and scene faces. `fountain3d.py` is a colliding soft-sphere
DEM with centimetre-scale default grains, not an airborne particulate model.
The chamber's optional `aerosol_step` already carries particle number/mass and
publishes `beta_ext`; the raincloud scenario does not enable that step. Spectral
accepts `volume_extinction` but it attenuates light and does not provide camera
in-scattering. No ribbon trail has yet been implemented. Keep any interim Phong ribbons explicitly a visual display of
authored atmospheric state, and route the same state to native photos before
claiming a shared diffusion result.

`light_table_cabling.py` now derives a downward route with declared slack and
passes its length and waypoints to the existing `electrical_hardware.build_cable`.
The returned Machine graph has separate positive and return copper conductors,
four connected terminal IDs, a visible mesh and resistance from the same route.
`tests/test_light_table_cabling.py` passes (2 tests), including a refusal when
the route would hit the floor without a contact model. This is an electrical
declaration, not an energized circuit: the programmer still needs Machine
electrical contacts and a bound switching/dimming law. Studio has not yet
placed these cable graphs, and laser gain does not depend on cable voltage or
current. Do not describe the leads as live in Studio yet.

## 2026-12-06 saved-HDR retouch and overhead return (Codex)

The existing Studio retouch controls re-rendered the completed focused job
`3f07db8063adcbacc7d0b1c0f4ad44d12e5a525cf460c6b9af49e3de55bd565c`
without re-tracing it. I selected **Manual scene-linear white** `0.04`, with
linear luminance tone and the reference display look. Studio recorded this in
`retouch.json` and produced `preview-900002.png`; the original
`exposure-000001.npz` and baked `preview-000001.png` remain available. The
retouched 128×128 image is retained at
`artifacts/light-table-native-worker-gate/real-studio-native-t5-focused-retouch-white-0p04.png`
(SHA-256 `f3505072a1e2aec8b276327af89368d13e5dc2e336621ae0a0972d020bf44d28`).
It visibly resolves three small, separate red, blue and green points on a
mostly black frame. This is a display adjustment, not radiometric calibration
or a new native transport result. The Studio panel still labels the gobo
overlay “normalized native UV amplitude preview; not calibrated irradiance.”
An 8-bit pixel read of this saved preview finds 18 pixels with any channel at
least 12. They form a red-dominant cluster at rows 49–50 / columns 70–71
(peak RGB `192,0,54`), a blue-dominant cluster at rows 57–59 / columns 69–71
(peak `50,0,111`), and a green-dominant cluster at rows 63–64 / columns 77–79
(peak `69,114,0`). The native UV archive independently has nonzero 450,
550 and 650 nm amplitudes at row 151 and columns 103, 123, and 140–141;
its `rgb_weights` map those lanes to blue, green and red, respectively.
These are two views of the same saved transport job, but a camera-to-UV spot
position match has not been established.

After retouch, I minimized the photo panel, used **Frame & focus subject** and
enabled **Table setup view**. Browser state confirmed top-down setup view on,
orbit lock on, upper fill strength `0.50`, and overhead drop `2` Studio units.
This restores the requested subdued overhead inspection view; the retouched
photo remains attached to its saved job.
An attempted closer Phong inspection after this receipt changed the Studio
view and marked the active photo scene stale, clearing its live UV preview.
The saved native job and its retouched image remain intact. I restored Table
setup view and orbit lock; the earlier card-facing Phong capture below is the
last live UV screen capture. A colored Phong/ray spot match remains open.

## 2026-12-06 focused Studio ray-card audit (Codex)

The signed-in Studio browser completed a third native T5 job,
`3f07db8063adcbacc7d0b1c0f4ad44d12e5a525cf460c6b9af49e3de55bd565c`,
after the free camera was aimed at the actual gobo from above the laser side.
Its existing Custom analytical camera was set to a 50 mm focal length and
293.28 mm axial focus. The recorded 128×128 camera projects the gobo's two
authored fixture triangles across approximately pixels X 59–89 and Y 24–103;
the card centre projects near `(73,63)`. The job completed with 2,766 emitter
roots, 49,152 sensor roots and `t5_fired=1`. Its native forward path record
has 35 gobo arrivals: `[16,3,16]` in the three band slots, of which
`[16,2,16]` crossed both the placed prism and lens. The `p11` UV archive has
35 accumulated hits and four nonzero amplitude texels (one 450 nm, one
550 nm, two 650 nm).

The ray preview is retained at
`artifacts/light-table-native-worker-gate/real-studio-native-t5-focused-128.png`
(SHA-256 `e2aa97c4a0d6da6c8b777340872b2c4cacf38f726434b15e702d6356ac7777ae`).
It is visibly noisy and the card is clipped white. Its saved linear sRGB HDR
contains distinct channel maxima **inside the projected gobo quadrilateral**:
red `0.03063` at `(row 49,column 71)`, green `0.006967` at `(64,78)`, and
blue `0.04151` at `(58,70)`. The saved display white is only
`1.64e-6`, several orders below those peaks, explaining the saturated
preview. These maxima support a three-band ray result on the card, but their
positions have not been matched to the UV texels or to the Phong marks; the
image is not a verified Phong/ray intensity or spot-position match. The
subsequent display retouch is recorded above. Browser control stopped after the
worker completed because the computer-use layer could not verify Chrome's
current URL; the top-down view was not restored in that session.

## 2026-12-06 card-facing Studio exposure (Codex)

After identifying the actual upright BA1-mounted gobo in the live Phong
view, the signed-in Studio browser saved the current design and completed a
second native T5 photo job,
`1bd1f4877827b80438c32cce0e2b1411ef82ad9b54c276979f13a40d99ab859b`.
Its `status.json` records one 0.1-second fixed:3 exposure, 2,766 emitter
roots, 49,152 sensor roots, `t5_fired=1`, one T2 prism, one T2 lens and five
T4 apertures. The browser reported `Photo complete · 1 frame(s) · 244.25 s
final exposure` and displayed the active normalized native gobo UV notice.
The new `p11` 256×256 footprint archive has six nonzero band texels (one
450 nm, three 550 nm, two 650 nm), total forward amplitude magnitude
`0.01272583`, and 36 accumulated hit counts. This is a diagnostic amplitude
page, not calibrated screen irradiance.

The real 875×799 Phong canvas capture with that UV page active is
`artifacts/light-table-native-worker-gate/real-studio-phong-gobo-facing-native-uv.png`
(SHA-256 `6946e64b640f5022b850d4c66b72ce12fddc531c946abc6d8c14b5e7b9a07bdf`).
It shows the actual upright gobo just left of the lens housing, with three
tiny bright marks across its face. At this framing the marks are nearly
achromatic: sampled bright pixels are `(212,206,206)`, `(189,191,186)` and
`(124,124,124)` RGB. This proves that the completed native UV page reaches
the correct Phong card but does not prove visible red/green/violet separation.
The photo's 128×128 ray preview is retained at
`artifacts/light-table-native-worker-gate/real-studio-native-t5-user-orbit-128.png`
(SHA-256 `80de392e6694ee22ab88f128db80572563bb5383743b2c0df7a60dfe2c8e6b5d`).
Its recorded camera target is approximately `(0.144,-0.295,0.150)` m;
the photographic pose follows the Studio orbit but does not record the
free-pointing Phong look at the card. In the resulting wide 128×128 preview
the card and its spots are not resolved for a pixelwise comparison.
The screen-side native fixture image remains the verified three-color ray
transport receipt. The live browser was returned to the subdued top-down
setup view (`studio-table-setup=true`, `studio-orbit-lock=true`, camera
height cleared).

## 2026-12-06 laser-side Phong diagnostic (Codex)

The signed-in Studio browser was taken out of the top-down setup camera,
orbited to the laser side of the optical bench, and its free camera was
raised to seven Studio units above the floor. The resulting real 875×799
Phong PNG is retained at
`artifacts/light-table-native-worker-gate/real-studio-phong-screen-facing-diagnostic.png`
(SHA-256 `2b9d3abf30696894b64800623706c94b8975a02a93e578c7a0954088c9154c07`).
Three very faint colored points appear above a black-framed gray rectangle.
Pixel inspection of the PNG found no chromatic pixels (maximum RGB spread 1)
inside an approximately 190×95-pixel region of that rectangle, while the
region above it contains 121 pixels with RGB spread greater than 3.
The authored gobo is a plain white card on a BA1 base; this screenshot does
not identify the black-framed rectangle as that card. The normalized native
UV notice had been active earlier in the same Studio page. A later browser
readback after the camera changes found the notice absent and the photo
status stale (`Design changed. Save it again before exposing another photo`).
Therefore this capture cannot verify the completed native UV texture on the
Phong gobo; its colored points are a separate preview observation. The
picture does not verify a Phong match to the completed native screen-side
ray image. The Studio browser was subsequently recovered and returned to
the subdued top-down setup view: `studio-table-setup=true`,
`studio-orbit-lock=true`, and camera height cleared.

## 2026-12-06 signed-in Studio photo and gobo preview (Codex)

The staged `Three lasers · subdued top` profile was restored in the real
Studio browser, with all 11 canonical optical parts. A local signed-in Studio
photo job, digest `1e6b17e6ffc9f3f59d3736cf0629ebc329e0b2bb0632554d5f27287600d14b45`,
completed using the Spectral native T5 pixel-cone sensor at 128×128, fixed:3
RGB, one 0.1-second slice and eight manual bounces. The worker recorded 2,766
emitter roots, 49,152 sensor roots and `t5_fired: 1`; the Studio browser
reported `Photo complete · 1 frame(s) · 346.688 s final exposure`. Its
`uv-footprints-slice-000.npz` receipt identifies the `p11` gobo at 256×256.
The browser subscriber displayed the normalized native UV amplitude notice,
confirming that it accepted the completed page. The finished ray preview is
retained at `artifacts/light-table-native-worker-gate/real-studio-native-t5-photo-128.png`
(SHA-256 `651aca86a06d09923002b35e9aea3d71a79c8e96187daab626a41ac457637ca9`).

The page has only five nonzero amplitude texels: 450 nm at `(151,103)`,
550 nm at `(151,123)`, and 650 nm at `(11,151)`, `(151,140)` and
`(151,141)` in `(row,column)` order. Their total amplitude is about
`0.0101318`, peak about `0.00476074`; the hit-count page sums to 36.
The three principal texels retain the earlier screen-side blue/green/red
ordering, but the additional red texel is far from that row. The Studio
camera's finished ray preview frames the wider room and does not resolve
three screen spots. A real 875×743 Studio Phong capture, taken close above
the gobo with that UV page active, is retained at
`artifacts/light-table-native-worker-gate/real-studio-phong-native-uv-top-close.png`
(SHA-256 `b064f6020c7f9e47ea5e0bb2a8ab6e31d007ada4717cd03231c1f3c767f311a1`).
The large square and triangular glass in that top view are the prism riser
and prism, not the gobo: the gobo's optical front has normal `(0,0,-1)` and
is edge-on from above. Colored spots are not discernible in this capture.
The browser was returned to the top-down setup view with the subdued fill
profile. These artifacts establish a completed browser job and subscriber
integration; they do **not** establish visible Phong/ray spot agreement. The
prior matched screen-side native fixture remains the stronger optical
transport image for the actual laser strikes.

## 2026-12-06 real Studio Phong top view (Codex)

The completed native screen-side photo's `status.json` records 1,931
forward photon arrivals on the gobo: 882, 125 and 924 in its three band
slots. Of these, 1,926 carry both prism and lens crossing marks
(882, 120 and 924); five do not. The three source populations therefore
reach the downstream card predominantly *through* the placed SF5 prism and
N-BK7 lens, rather than merely appearing in the intended geometric order.
The square part under the prism in the Studio view is its mounting riser;
the prism itself is triangular glass. These path counters do not imply
visible beams in the Phong air or radiometric agreement between renderers.

The retained completed browser job `666c604d57e054448e069b4365ed0112ee1d35733caddde4bab2568785ab1ae3`
was rechecked offline with Turing's actual `decodeStudioUvFootprints` and
`studioUvPreviewPixels` functions, reading its `status.json` and
`uv-footprints-slice-000.npz` without changing the account store. The
subscriber decoded the advertised `p11` page at 256×256, with four texels
of nonzero preview alpha and peak forward amplitude about `0.0247607`.
This confirms the retained archive still matches the current subscriber
format. It does not replace a fresh signed-in browser render of that page.

The latest completed native screen-side result
`image-three-lasers-native-screen-side-delta-cut-128/` was also checked
directly against its own `uv-footprints.npz` and `exposure-000001.npz`.
Its fixed:3 screen UV page has per-band peak texels (row,col)
`(151,103)`, `(151,123)`, `(151,141)` at 450/550/650 nm, with 1,931
recorded screen hits. Projection through the authored gobo triangles and
the matched 128-pixel camera predicts photo positions about `(60,77)`,
`(63,67)`, `(67,57)`. The corresponding blue, green, red photo channels
reach local maxima at `(63,72)`, `(65,71)`, `(63,59)`, respectively, all
within five pixels of their predicted strike regions. These maxima are
from the same completed native photo and corroborate spatial/color order;
they do not establish a calibrated Phong/ray intensity match.

A third real Studio capture, from an oblique orbit, is
`artifacts/light-table-native-worker-gate/real-studio-phong-three-lasers-oblique.png`
(SHA-256 `e81a347f35c2e24189ca8ac08bef25597f60da3ce0bb048056f49b4125b3d6ac`).
For this diagnostic view the two enabled shop fixtures were lowered to an
18-foot ceiling drop; their source levels stayed 0.1 and the shop rack
dimmer stayed 0.01. The captured view shows a bright segmented fixture
face above the table and the staged optical hardware beneath it. This is
evidence of Studio fixture presentation, not optical beam visibility or
calibrated fill. After downloading it, `Load selected` restored the saved
`Three lasers · subdued top` profile: the shop fixtures are disabled, the
upper fill slider reads 5, and the top-down setup view is active again.

An additional real Studio wide top-down Phong PNG includes both ceiling
shop-light housings and the complete laser/prism/lens/gobo chain:
`artifacts/light-table-native-worker-gate/real-studio-phong-three-lasers-wide-fixtures.png`
(SHA-256 `42107b81e1c1c64e4c88bfbafffe288f5197ff567b0705fa9f0d5bf6e4e3f9e8`).
In that browser state both shop fixtures were enabled, moved to X -3/+3 and
Z -1.2 Studio units, with source level 0.1 each and the shop rack dimmer
0.01. The same raised overhead fill, table lamps and optical parts remain.
The lamp housings are in frame, but this top-down camera looks at their
backs; the image does not show their downward-facing emitting surfaces or
prove a visible bulb-glow effect. It is brighter than the preceding subdued
close view, despite the small emission settings, so the preceding image is
the requested less-bright top-down reference.

The isolated Chrome page at `127.0.0.1:8770/marble_studio.html` does have
the optics station; it is nested inside the collapsed "Advanced: individual
materials and backdrop mats" panel. In the live Studio UI, the optics bench
was enabled and all 11 parts of `canonical-lighting-three-lasers.json` were
placed in the same order, on the same table or part supports, with its exact
X/Z/yaw/level values. The UI's 304.8 mm Studio unit matches that fixture.
The part controls were read back after placement. The browser lighting
profile `Three lasers · subdued top` was saved locally and the UI confirmed
`11 / 32 parts`.

The existing Studio light controls then set all ten fixtures dark, enabled
the two table lamps at slider 18 (display 1.80), and set the upper fill to
slider 5 (display 0.50). Both ceiling shop lights were disabled. The upper
fill's drop below ceiling was reduced from 17.9 to 2 Studio units, raising
its fixture. With Studio's actual top-down table setup camera active, the
Phong PNG capture completed at 875×799. Its downloaded bytes are preserved
as `artifacts/light-table-native-worker-gate/real-studio-phong-three-lasers-subdued-top.png`
(SHA-256 `65ff302faa4d37280c792fcf8171d035ecce6ddf317665cd0391185b237cb4cf`).
It visibly places the three laser modules upstream of the triangular prism
on its square riser, followed by the lens housing and the downstream gobo
card. This is a real Studio Phong hardware and low-fill view, not a colored
beam-footprint claim: the signed-out browser has no completed account photo
job for the UV texture subscriber to display. The separate completed native
ray photo with three gobo strikes remains the optical transport receipt.

## 2026-12-06 T5 delta-cut caustic correction (Codex)

Managed Spectral head `1a67fe84b4816a50b84e620aa0324fbdbd623eed`
repairs the VCM balance denominator on both CPU and GPU. The exact
screen-side bench's gobo front is fixture triangles `11640–11641`, native
scene triangles `11672–11673` after the 32-triangle prefix. A temporary
native chain print on a first-surface gobo weld showed a three-vertex path:
the gobo diffuse endpoint followed by two delta optical proxy endpoints.
Its two hypothetical VC cuts had densities about `1.19` and `1.00`, while
the selected VM density was only `1.49e-5`. Those VC cuts cannot connect to
their delta endpoints. Counting them reduced the real gobo weld's merge
weight to about `7e-6`. The sampled internal delta edges still contribute
their densities when a connection cut lies elsewhere in the path.

CPU `candidate_merge_density` now uses the same `vertex_connectable` test
as the CPU connection pass for each competing VC cut. GPU
`vcm_merge.comp.glsl` now checks both cut endpoints against the actual
`BDPT_PDF_FLAG_DELTA_SPECULAR` bit, `1u<<16`; its former local constant
used `1u<<2` and did not recognize these delta proxies. In one 64 px
diagnostic with identical authored geometry, the gobo weld's pre-MIS
energy was `1.204` RGB. The old denominator left about `8.1e-6`; excluding
unavailable cuts left about `1.203` and resolved three colored strikes.
The temporary triangle-specific diagnostics were removed before the commit.

The complete 128 px native T5 worker then finished one 0.1 s shutter slice
at `artifacts/light-table-native-worker-gate/image-three-lasers-native-screen-side-delta-cut-128/`:
2,736 emitter roots, 49,152 sensor roots, T5 fired, zero connection
overflow, CPU merge energy `4.60302` RGB, and visibly separate red, green
and violet strikes on the gobo. In its linear HDR, 31.1% of RGB energy lies
in the union of three 9×9 patches at the ordinary GPU ray photo's peak
sites, versus 2.0% for the prior suppressed-merge native run. Different
source populations and estimators still preclude absolute brightness
parity. The Release native target built, and the focused emitter, optical,
region, atlas and CPU/GPU merge suites passed `58/58`. The glass merge
gate now checks three independently sampled CPU/GPU populations: each
has substantial weld energy and their pooled energies agree within 20%.
An earlier single-population test sometimes missed that tolerance; five
additional high-root parity pairs clustered near `0.21` RGB on both sides.
The signed-out Studio browser still prevents a completed-photo Phong
frame check, so Phong/ray presentation parity remains open.

## 2026-12-06 Studio account gate and screen energy audit (Codex)

The isolated Chrome Studio page at `127.0.0.1:8770/marble_studio.html`
served the current export, but its UI reported that account assets require
sign-in, listed no saved designs in this browser, and showed no render jobs.
The saved light-table scene and its completed-photo Phong subscriber could
not be visually verified in this signed-out session. No new photo was
submitted and the account gate was not changed.

The matched 128 px screen-side HDRs provide a more specific T5 image gate.
For the three 9×9 patches centered on the ordinary GPU ray photo's red,
green and blue spot peaks `(68,60)`, `(63,70)` and `(58,78)`, respectively,
the ordinary GPU image contains 56.66% of its total RGB energy, has 208
positive pixels, and shows three separate spots. The corrected full native
T5 image at `image-three-lasers-native-screen-side-linear-beta-128/` puts
2.04% of its total RGB energy in those same patches and has all 16,384
pixels positive. A prior temporary first-surface, merge-only diagnostic at
`image-three-lasers-native-vm-first-surface-128/` put 42.02% there with
188 positive pixels. These independently sampled images have different
estimators and source populations, so the fractions measure spatial
concentration, not calibrated brightness or estimator parity. The first-
surface diagnostic predates the final linear-beta correction and is a shape
receipt only. The full native T5 field is still too broad for a three-spot
product image; investigate its connection and merge path-family
contributions on the gobo before tuning display exposure.

A temporary per-camera-vertex diagnostic build then ran the same complete
screen-side scene at 64 px, one 0.1 s shutter slice, with the final linear
root beta. Its all-pairs connection energy was `7.607e-4` RGB: camera vertex
indices 0, 1, 2 and 3 contributed `3.7256e-4`, `3.0705e-4`, `7.5319e-5`
and `5.7408e-6`, respectively. The existing CPU VCM pass stored 4,372 light
vertices, found 72,209 surface matches and 25,821 positive bands, and added
`8.23863e-6` RGB at its 2 mm radius. The completed 64 px HDR had all 4,096
pixels positive; the union of three 5×5 patches around the corresponding
half-resolution spot sites held 3.00% of its RGB energy. The attempted first
run with `--max-epochs 1` was rejected by the native T5 still-camera contract;
the successful run omitted that incompatible option. The diagnostic source
edit was restored, the managed Spectral tree is clean, and the canonical
Release `_spectral_kernels` target was rebuilt. Logs, config and image are
retained as `native-screen-side-depth-64.log`,
`config-three-lasers-native-screen-side-depth-64.json`, and
`image-three-lasers-native-screen-side-depth-64/` in the ignored audit
directory. These figures locate the broad connection contribution at both
first and later camera surfaces; they do not justify suppressing those
families or altering the physical source and BSDF laws.

## 2026-12-06 emitter replay and T5 beta correction (Codex)

Managed Spectral head `ebacab9727149ed604d28551bdf686b9a65d070f`
repairs two independent SourceRec12 replay errors. The native emitter sampler
starts each ray `EPS*200 = 2e-7 m` beyond its emitting face, but the Studio
native photon and T5 replay paths had submitted the stored face position
directly. On the exact 2,736-root bench, 1,195 light subpaths then hit their
own emitter triangle at zero distance. Both replay paths now share the
native launch offset at `submit_rays`, while SourceRec12 keeps its face
position for the existing timed relocation and area-NEE contracts. The
light-only exact-bench audit now has zero self-hits and about 1,906 gobo
arrivals at vertex 2, up from about 1,032. The ordinary GPU Studio caustic
photo retains three separate spots, and its independent native UV page rose
from 698 to 1,296 gobo hits for one photon population with unchanged peak
bins `(151,103)`, `(151,123)`, `(151,141)` for 450/550/650 nm.

The native emitter spectral root is already linear beta `area * emission /
sample_count`. The caustic photon pass takes `sqrt(beta)` because it later
squares amplitude into flux. Studio T5 consumes beta directly, so its replay
now submits the recorded linear value. The full 128 px screen-side T5 bench
completed with 49,152 camera roots, 13,425 light vertices, zero connection
overflow, all-pairs RGB energy `0.02966`, and merge RGB energy `0.000308863`.
Before that beta correction, a run with the corrected launch point had
all-pairs `177.9` and merge `1.74647`; the populations are independently
sampled, so these figures show the scale error rather than pixel parity.
The native preview still auto-exposes a broad noisy connection field. This
run does not establish calibrated Phong/ray brightness or convergence.

The regression test replays actual native roots and rejects own-triangle
first hits; a separate bridge test checks linear T5 beta and the native
launch point. The focused native-emitter, Studio optical, region, and atlas
suites passed `39/39`; the native-emitter suite alone passed `17/17`. The
exact-bench light-only audit script and logs are retained under
`artifacts/light-table-native-worker-gate/`. The original SourceRec12-face
offset attempt was reverted because timed relocation projects face points;
its transient test failure is explained by that boundary and is not an
unresolved failing test.

The ignored `audit-uv-photo-projection.py` maps the corrected native UV page's
450/550/650-nm peak bins through the authored two-triangle gobo UVs and the
matched screen-side Studio camera. Its pinhole predictions are approximately
`(row,col)=(60.09,76.58)`, `(63.28,66.94)`, `(66.72,56.53)` in wavelength
order. The ordinary GPU ray HDR after the replay correction has blue/green/
red peaks `(58,78)`, `(63,70)`, `(68,60)`, each within four pixels of its
corresponding projected peak. This checks gobo spot position and spectral
ordering across the native UV page and Studio ray photo. The Phong subscriber
uses that same UV page as a normalized amplitude texture; its actual browser
frame and relative brightness have not been verified against this HDR.

## 2026-12-06 merge weight and film orientation (Codex)

Managed Spectral head `513263264e982080038e603e7d9565d709bbf339`
replaces CPU and GPU VCM's `beta_camera * beta_light * f / denom` with the
balance weight `selected / denom` times the local disk kernel `1 / area`.
This matches the sampled-edge throughput contract already used by T5's
connection pass. The Release native target built, the live CPU/GPU VCM gate
passed, and the existing CPU/GPU connection parity script passed. The bounded
glass fixture gave CPU/GPU merge energies `0.0146073`/`0.0151061`; the old
normalization gave about `0.2065`/`0.2004`. The gate now rejects the old
overweighting. The full 128 px bench at
`image-three-lasers-native-gobo-vcm-balanced-128/` completed with 49,152
sensor roots, 77,175 local matches, 26,903 positive merge bands, merge RGB
energy `0.451846`, and all-pairs RGB energy `16.32`. Its image still shows
broad room illumination.

A temporary diagnostic build omitted all-pairs connections and later camera
vertices. Its 128 px first-surface weld image at
`image-three-lasers-native-vm-first-surface-128/` visibly resolves three
colored strikes, with native displayed channel peaks at row/column
`(58,68)` red, `(69,58)` green, `(63,55)` blue. The GPU caustic photograph
using the original camera had red/green/blue centers near `(65,59)`,
`(64,67)`, `(65,76)`. Native `ray_pipeline_get_sensor_image_linear` already
reverses the film-right axis; `render_native_t5_sensor` then reversed it a
second time. Removing that second reversal maps the diagnostic peaks to
columns `59`, `69`, `72`, aligning the red/green order with the GPU spots.
This orientation fix is committed at
`f96834d7a29752785d520ac4733853ea1e9cf30c`; the temporary diagnostic
source edits were restored and the canonical native target rebuilt. The
three focused Studio suites passed `23/23` after the orientation change.

The matched screen-side comparison configs
`config-three-lasers-{gpu,native}-screen-side-128.json` moved the camera
to `[.24,-.21,.285]` and used the same 55-degree view and small pupil.
The GPU worker produced its three spots at `(62,60)`, `(63,70)`, `(58,78)`
in one epoch. Native T5 completed with all-pairs RGB energy `92.31` and
merge energy `0.916233`, but its photo remained a noisy broad field. Both
paths' independent UV pages had the same 450/550/650-nm peak bins
`(151,103)`, `(151,123)`, `(151,141)`, so light-side gobo strike positions
are stable. The different photo estimators and source populations do not
support a brightness-parity claim. The original camera does not lie on the
lens's 3D centerline; the horizontal reversal was a film orientation error,
not evidence of looking through the lens. Native connection energy and
Phong/ray brightness comparison remain open.

## 2026-12-06 native merge location audit (Codex)

A one-run temporary profile of the exact 128 px, three-laser bench is retained
at `artifacts/light-table-native-worker-gate/vcm-location-128.log` and its
image at `image-three-lasers-native-gobo-vcm-location-128/`. This pass had
49,152 sensor roots, 2,425 stored light vertices, 77,150 local merge matches,
and 25,741 positive merge bands. The first camera surface contributed
`0.365748` merge RGB energy. Later camera surfaces contributed `393.868`,
almost entirely one path of `393.292` at world position
`(7.3152, 1.9636, -2.6215)` and image row/column `(35.15, 105.76)`.
The all-pairs connection pass contributed `15.30`. This sample is dominated
by a distant room path and is not evidence of calibrated gobo illumination.
The previous unprofiled full bench had only `0.384923` total merge energy,
showing that the later-path tail can be highly unstable across runs. The
temporary profiling source edits were removed after the audit; the managed
Spectral checkout remains at `59b7472` with a clean source tree. The
canonical `_spectral_kernels` binary rebuilt successfully after the restore.
Investigate
the later-path PDF/throughput chain and isolate the first-surface screen
response before changing image exposure or altering the bench optics.

## 2026-12-06 CPU VCM on the exact bench (Codex)

Managed Spectral head `59b7472fa42adc358966693a780bda4eeddf712e`
now runs the existing VCM weld strategy over CPU T1–T4 path records when the
Studio fixture requires CPU traversal. The CPU pass uses the GPU merge's
local radius, same-material/normal filters, spectral endpoint response,
sensor tent, and balance-denominator cut set. It includes camera vertex zero,
which native BDPT records define as the first surface hit. The GPU VCM shader
also now admits that first surface and binds the `t5_n_mats` uniform actually
read by its shared material evaluator; before the fix, thousands of candidate
surface matches yielded **zero** material responses. The CPU denominator
initially excluded discrete-probability cuts beside a delta traversal and
overstated merge energy by about 20× in the controlled glass fixture. It now
retains those cuts, matching the GPU VCM shader.

The Release `_spectral_kernels` target built. The existing CPU/GPU connection
parity script passed, and the new live VCM gate passed. In a controlled
8,192-light-root glass fixture, separate CPU and GPU runs produced merge RGB
energies about `0.2065` and `0.2004`; individual pixel maps have high sampling
variance and are not a pixel parity claim. The three focused Studio optical,
region and atlas suites passed `23/23`. `test_native_bdpt_work_plan.py` could
not collect in this service Python because `torch` is absent; no dependency
was installed.

The full 128 px three-laser fixture completed with CPU VCM at
`artifacts/light-table-native-worker-gate/image-three-lasers-native-gobo-vcm-128/`.
Its T5 pass had 49,152 sensor roots, zero connection overflow, 2,460 stored
merge-eligible light vertices, 78,503 local surface matches, 27,183 positive
merge bands, and finite added merge RGB energy `0.384923`. The preview still
has a strong broad connection field rather than three clean colored screen
spots. This establishes that exact CPU merging executes on the real bench;
it does **not** complete the Studio image or Phong/ray parity requirement.
The native connection field and merge-only screen contribution need further
measurement against the existing GPU caustic-map photo.

## 2026-12-06 browser admission and native merge audit (Codex)

### Matched 128 px screen-image comparison

The ignored diagnostic configs `config-three-lasers-{gpu,native}-gobo-matched-128.json`
have identical fixture, camera, and emitter declarations; only the native
config selects `camera_estimator=native-t5`. Both used the same saved
`payload.npz`, with the camera at `[.207,-.21,.23]` looking toward
`[.207,-.223,.314]`, one T2 prism, one T2 lens, five T4 apertures, and
11,754 effective scene triangles. The ordinary GPU worker completed 12
epochs, 98,304 sensor sites (six full 128² passes), and 111 positive HDR
pixels in `image-three-lasers-gpu-gobo-matched-128-full/`. Its linear RGB
screen spots are centered at row/column `(65,59)` red, `(64,67)` green, and
`(65,76)` blue. The native T5 worker completed one 49,152-root (three-band)
sensor sweep in `image-three-lasers-native-gobo-matched-128/`, with T5 fired,
zero connection overflow, and 16,384 positive pixels. Native RGB sums were
`[3.2210,10.2570,2.3545]`; its 7×7 patches at the three GPU spot sites
were broadly green and did not contain corresponding peaks. The GPU had
different source-population and sensor-sampling counts, so these are a
matched-geometry qualitative comparison, not absolute irradiance parity.
The result strengthens the need for a camera-side merge of the sampled
post-prism screen arrivals; a CPU all-pairs connection pass alone is not a
finished caustic photo of this bench.

An isolated Chrome tab served the current Studio export at `127.0.0.1:8770`
and exposed the new `Exact bench optics (native T5)` choice. Its 128 px,
0.1 s photo attempt did not enter the renderer: `POST /api/marble_photo`
returned HTTP 403 on each retry. The tab's Studio UI explicitly reported
that account assets require sign-in and showed no account jobs. The retries
were canceled. This is an account-session gate, not a native T5 render failure;
the server's access policy was left intact. An authenticated browser exposure
and its Phong/ray comparison remain open.

Source inspection confirms the full Studio CPU T5 route runs the existing
`run_t5_allpairs` connection pass. The existing VCM merge is GPU-only
(`vcm_grid` and `vcm_merge.comp.glsl`); the full Studio GPU route is gated for
authored regions and framed exact T2 optics. The connection pass cannot be
assumed to resolve the three caustic gobo spots seen in the forward photon
image. A CPU merge would need to share the established path density, endpoint
response, sensor tent, and normalization conventions with the GPU VCM path;
the GPU shader's `beta * beta * response / denominator` differs from the CPU
connection pass's `beta * beta * responses * geometry * selected/denominator`,
so copying the shader without a matched estimator test would be premature.

## 2026-12-06 native T5 Studio photo route (Codex)

Managed Spectral heads `56a052d30e15c62696d45dc4cfd2335816198fec`
and `495d377b14864d96eb2cf741ac345f4f07dcb363` publish a native
sensor image through the existing HDR, preview, and status path and add an
opt-in `native-t5` worker route. The route submits canonical SourceRec12
emitters and a T5 pixel-cone sweep through the already registered T2 prism,
lens, and T4 aperture contexts. It integrates timed shutter intervals,
including camera-routed flash and dark intervals, and publishes the existing
native gobo UV archive. The default GPU photo route remains available.
Authored Studio regions still use T5's CPU connection pass.

The saved three-laser full scene completed at 4×4 with one prism, one lens,
five apertures, 1,513 wave patches, 2,736 emitter roots, T5 latch fired,
finite nonzero HDR, and a native gobo UV page. The same full scene completed
at 24×24 in `artifacts/light-table-native-worker-gate/image-three-lasers-native-t5-full-24/`:
576 sensor sites, T5 latch fired, 1,660 nonzero HDR sensor entries, and
finite linear RGB sum about `0.10379`. The 24×24 image is a diagnostic crop,
not a calibrated product photograph. Separate completed 4×4 receipts in
`artifacts/light-table-native-worker-gate/` cover the static T2 chain, a
camera-routed timed flash, and a staged pinhole with T4 rim waves. The full
4×4 pass allocated about 2.38 GB of wave state, so memory remains a practical
limit for this fixture. Focused Spectral tests passed `16/16` with the
abstract tensor backend and managed Turing path. An earlier broader film
response run had 13 existing fake-renderer failures and 66 passes.

Managed Turing head `627151bddd5b72669854fe36427d8ee76a87ed6a`
admits `camera_estimator=native-t5` only for corrected RGB transport, manual
bounce depth, one untiled still camera, and a Studio fixture. Studio exposes
that option as “Exact bench optics (native T5).” The photo admission suite
passed `34/34` with the intended engine_toy root and abstract backend; its
JavaScript camera packet check passed. An isolated server on port 8770 was
restarted against these managed branches, its export served HTTP 200, and
the browser showed the camera selector and option. A photo submitted from
that browser has not yet been observed, and Phong/ray exposure parity remains
unmeasured.

### 64-pixel gobo framing audit

The same complete fixture finished 64×64 native T5 stills. The upstream
optics-probe camera in `image-three-lasers-native-t5-full-64/` gave finite
nonzero HDR but only a corner of the frame was useful. Replaying the saved
Studio gobo pose in `image-three-lasers-native-t5-gobo-64/` exposed a severe
blue bias, raw RGB sums `[0.000472, 0.000147, 0.647083]`. Removing T4 in
`image-three-lasers-native-t5-gobo-t2-64/` left that bias, ruling out the
aperture graph. The native sensor sweep at `ray_tracer.cpp` cycles one
wavelength per aperture sample; the new wrapper had requested only one, so
it exposed only the 450 nm lane. The wrapper now requests three samples per
pixel, checks `3 × resolution²` submissions, and converts native film axes
to the established Studio photo orientation in managed Spectral head
`e2b89cb1527fc5db5b28c1b6e23203e230946869`.

After the three-band fix, the full gobo pose completed at
`image-three-lasers-native-t5-gobo-rgb-64/` with 12,288 sensor roots, finite
HDR, and raw channel sums `[0.9017, 2.6677, 0.6039]`. A diagnostic camera
placed between the lens and screen also completed at
`image-three-lasers-native-t5-gobo-clear-64/`, with sums
`[0.8591, 1.9919, 0.7833]`. An oriented replay at
`image-three-lasers-native-t5-gobo-rgb-oriented-64/` completed with 12,288
sensor roots and finite HDR. These low-sample runs vary in their individual
pixel values; their previews show broad field
color and do not resolve the three separated screen spots of the earlier
photon-map image. The native T5 connection image and the forward photon-map
spot image need a matched scene and image comparison before Phong/ray color
or brightness parity can be claimed.

## 2026-12-05 shared T2/T4 camera registration (Codex)

Managed Spectral head `dcbe757332b5898a91fe96501904192f5ca06111`
installs the existing T4 aperture graph in `create_native_t5_tracer`, after
the placed T2 lens and prism contexts. The forward caustic photon pass now
uses that same registration instead of installing T4 separately. This puts
the canonical aperture graph on the tracer used by an optional native Studio
camera without changing the T2 or T4 optical laws.

The canonical housing test configured a native camera and T4 graph together,
launched a rim-adjacent ray, and observed a generated wave arena. Its existing
forward lens-plus-rim photon check still passed. The focused optical, atlas,
region and camera tests passed `25/25`. The full saved pinhole exposure was not
rerun: its prior completed status reports about 2.38 GB of native wave state.
The worker still publishes its GPU mesh-camera image; native T5 camera dispatch,
shutter integration, HDR/status publication, and Phong/photo parity remain open.

## 2026-12-05 T5 glass-connection validity (Codex)

Managed Spectral head `8feadeb1c9079ab99502501b16471acd911e43a2`
applies the historical audit's conservative B.2b rule: a T5 straight
camera-to-light segment is occluded by an intervening transmissive mesh.
Fresnel attenuation along that straight segment was not a Snell-bent path.
Sampled T2/T3 rays through exact optics and glass keep their native
refraction; only this invalid T5 connection strategy is rejected. CPU and
GPU shadow paths now agree, and the unused GPU Fresnel-only connection
helper was removed.

The Release `_spectral_kernels` build passed. The existing CPU/GPU parity
fixture passed on diffuse and partial connector glass, with the partial
glass image reduced from about `0.782` before rejection to `0.311` in one
run. A targeted glass pane across contributing receiver-to-emitter
connections produced **zero** T5 image energy on CPU and GPU, while the
no-pane fixture stayed near `1.16`; that case is a regression gate in
`tests/t5_cpu_gpu_parity.py`. First-camera-hit delta glass also remained
zero. The focused BDPT/Studio optical suite passed `21/21`.

The saved 4×4 Studio CPU T5 probe still completed with 624 emitter roots,
16 sensor roots, no connection-record overflow, and finite image sum
`0.02547` in one 8/5-bounce run. The small change from the previous `0.01839`
is within this short stochastic fixture and does not establish calibrated
brightness. Full Snell-bent T5 connections, exact-context connection
handling, and the full Studio Phong/photo comparison remain open.

## 2026-12-05 T5 sampled-edge density correction (Codex)

Managed Spectral head `2246915c50a58f30e55c397926f757e6134a9189`
changes CPU and GPU T5 connection contribution from connection geometry
divided by the full path-strategy density sum to connection geometry
multiplied by the balance-heuristic weight (`selected_pdf / denom`). It
retains T3's material and Fresnel amplitude transport. The prior audit's
claim that T5 must divide its carried beta by the full density is marked
historical in `WORKPLAN_and_AUDIT.md`, and the paired T3/T5 inline comments
now describe the corrected relationship.

The native path-record snapshot from the same Studio fixture supplied a
diffuse-edge check: a light path's first sampled room edge had distance
squared `63.3436 m²`, outgoing/arrival cosines `0.2492`/`0.6327`, solid-angle
PDF `0.07616`, and area PDF `0.0007607`; its recorded beta ratio across the
edge was `0.05979`, the material transport factor. Thus the shrinking area
PDF is already canceled for that sampled diffuse edge before T5 applies MIS.
The ignored `inspect-t5-path-records.py` and `t5-path-records.npz` preserve
this diagnostic. The source probe can reproduce the snapshot with
`T5_SNAPSHOT_ONLY=1`.

The Release native build passed. The existing CPU/GPU parity script passed
diffuse, connector-glass, and camera-first-hit-glass cases. The 21 focused
native BDPT/Studio optic tests passed. On the saved 4×4 Studio scene with
five light bounces, CPU T5 image sums at camera limits 3/4/5/6/7/8 were
`0.00740`, `0.01090`, `0.01510`, `0.01822`, `0.02113`, and `0.01839`.
The prior depth-8 sum was roughly `2.00e15`. These values fix the observed
depth explosion; they do not establish absolute irradiance calibration or
GPU parity on the full Studio scene. GGX normalization, connections through
refractive boundaries, and Studio Phong/photo brightness remain open.
An attempted full-fixture GPU T5 probe stopped before transport at the
existing native gate: `[Studio-region] native GPU T1/T3 lacks authored region
traversal; use CPU stages` (`ray_pipeline_create failed`). The controlled
CPU/GPU parity fixture has no authored Studio regions; it cannot substitute
for full-scene GPU parity. The ignored diagnostic supports `T5_USE_GPU=1` to
reproduce that gate without changing the production scene.

## 2026-12-05 T5 depth/PDF diagnostic (Codex)

The saved Studio 4×4 fixture was rerun through the existing CPU T5 connection
pass with fixed camera and light roots while varying the allowed path depth.
With one light bounce and camera limits 3/4, the linear image sums were
`0.00836`/`1.91686`. At camera limit 4, light limits 2/3/4/5 gave sums
`77.2844`/`2542.53`/`10855.6`/`86673.9`. With camera limit 8 and light
limit 5, the sum was about `2.00e15`; the 12 largest `geometry / strategy_pdf
× MIS` scales all used `(s=8,t=5)` and selected PDFs near `7e-27` to
`5e-26`. These are native T5 runs, not a tone-map effect. The ignored
`artifacts/light-table-native-worker-gate/probe-t5-pdf-scale.py` now prints
the selected strategy counts and largest scales and accepts
`T5_CAMERA_BOUNCES`/`T5_LIGHT_BOUNCES` for repeatable depth sweeps.

Source inspection locates a possible estimator-accounting fault: opaque T3
propagates a sampled diffuse or GGX child with `amp *= material reflectance`,
while T5's selected strategy density multiplies the area PDFs for those
sampled edges. T5 then divides `beta_camera × beta_light × two endpoint
responses × connection geometry` by the full strategy-density sum. The
numerator has no explicit geometry factors for earlier sampled edges. For a
cosine-sampled diffuse edge, `BRDF × geometry / area PDF` can already reduce
to its reflectance factor; whether that normalization is being counted twice
must be checked with a controlled path oracle. GGX and delta paths need
separate checks before changing the shared estimator or T3 amplitude law.

## 2026-12-05 T5 first-surface and amplitude repair (Codex)

Managed Spectral head `6dd9e6532dca0bc6eb178e4988ba7395ed39f64e`
repairs two concrete CPU/GPU T5 disagreements. The camera side record's
vertex zero is the **first surface hit**, not a virtual sensor endpoint.
Previously CPU T5 allowed a delta glass vertex to connect and returned a
unit sensor response there; GPU T5 rejected that delta vertex. Both now
reject delta connection endpoints and evaluate the actual first surface's
material response. The GPU-resident packer no longer labels that surface
as a sensor endpoint. The GPU material evaluator also takes the square root
of MatBuf slot 2's **power** reflectance when T5 needs amplitude magnitude,
matching the CPU material cache and T3 beta convention.

The Release `_spectral_kernels` build passed. `tests/t5_cpu_gpu_parity.py`
now compares untone-mapped linear accumulators on its diffuse fixture and a
small glass pane across the connector, then checks that a one-bounce camera
path ending on delta glass contributes zero on CPU and GPU. It passed three
runs; the two repeated runs gave relative L2 below `3.1e-7` for both
diffuse and connector-glass cases. The focused native BDPT and Studio optic
suites passed `21/21` with the outer workspace and engine_toy on
`PYTHONPATH`. The old large-pane, two-bounce parity setup gave strongly
varying GPU/CPU totals in a scene that also changes and splits camera subpaths;
its earlier failure is retained in the ignored diagnostic artifacts, not
claimed as a controlled connector comparison.

The saved Studio 4×4 T5 diagnostic after this repair still produced roughly
`2.11e15` raw image units with a minimum positive strategy PDF near
`1.29e-28`. That is smaller than the prior run but remains far beyond a
credible calibrated photo. Root PDF normalization and developed-room path
geometry still need an oracle-level check. The existing straight-line
connection through refractive material (Fresnel attenuation without a
Snell-bent route) also remains a known physical limitation; the audit in
Spectral's `WORKPLAN_and_AUDIT.md` identifies it separately.

## 2026-12-05 completed browser gobo handoff (Codex)

The real Studio page at `http://127.0.0.1:8770/marble_studio.html` loaded
the browser-saved `Light table three lasers` lighting profile. Selection in
the profile menu alone did not load the station; pressing `Load selected`
restored the prism riser, lens mount and downstream gobo in the top-down
`Table setup view`. The saved exposure rig showed upper fill at 0.10 and
table left/right at 2.00 each.

From that loaded page, a 128 x 128, fixed:3, 0.1 s, one-substep, manual
8-bounce photo completed under digest
`666c604d57e054448e069b4365ed0112ee1d35733caddde4bab2568785ab1ae3`
in the retained local server state. Its `status.json` records `complete`,
one T2 prism, one T2 lens, five T4 apertures, 1,513 wave patches, and the
native `uv-footprints-slice-000.npz` page for gobo `p11`. The last source
population counted screen hits `[8,1,8]` at 450/550/650 nm, with
prism-and-lens crossings `[8,1,7]`; none carried a T4 rim-wave flag.
The browser photo viewer showed its sparse short-exposure ray image, and
Studio visibly displayed `Gobo: normalized native UV amplitude preview;
not calibrated irradiance.` over the Phong canvas. The note persisted when
the photo viewer was minimized and the setup camera switched top-down.
This verifies the completed native UV page reaches the real Phong subscriber.
The photo camera still used its narrow built-in close-up aimed at the subject,
so the displayed photograph does not frame or resolve the gobo spots. The
Phong screen footprint is not yet a measured brightness match to that photo.

## 2026-12-05 T5 intensity investigation (Codex)

The saved three-laser Studio fixture's worker-order 24×24 film-sensor T5
image sums to `1.1790993956e18` raw native units. Its largest pixel holds
about 5.3% of that sum, so the excessive scale is not a single isolated
pixel. The ignored 4×4 diagnostic
`engine_toy/artifacts/light-table-native-worker-gate/probe-t5-pdf-scale.py`
retained connection records for 16 camera and 624 light roots. It recorded
245,140 candidate connections, 79,012 visible; their positive strategy PDFs
range from `1.62e-30` to `4.17e24`. The recorded geometry/PDF/MIS factor
reaches `2.27e27`. The native CPU connector computes that factor before
applying endpoint spectral response, so the large values have a concrete
connection to its current estimator. The GPU shader documents the same
unnormalized-beta, geometry-over-MIS-denominator contract. This measurement
does not establish whether those tiny densities are legitimate rare paths,
an optical Jacobian error, or a PDF-domain mismatch. Do not apply a guessed
display divisor or publish this raw result as a calibrated Studio HDR photo.

A controlled depth sweep on the same saved geometry sharpened the diagnosis:
with light/camera bounce caps 2/2, the 4×4 T5 connection pass had no
overlapping spectral bands and produced zero connection energy; at 3/4 it
produced about `4.8e2` image units, with minimum visible strategy PDF
`6.50e-16`; at 5/8 one run produced about `9.54e15` image units and PDFs
down to `4.13e-34`. Of 7,790 visible connections below `1e-20` in that
last run, most were long paths such as strategy `(9,6)`, `(8,6)`, and
`(9,5)`. The camera's 256 recorded prism/lens optical Jacobians ranged
from about `0.43` to `2.33`, so these individual interface factors alone
do not explain 30-plus orders of PDF range. A separate existing diffuse
T5 parity fixture returned image sum `85.42` with minimum visible PDF
around `0.0023` and maximum geometry/PDF/MIS factor around `384`.
Removing the placed T2 prism and lens from the same 4×4 probe did not remove
the divergence: zero optical events, minimum visible PDF `3.62e-40`, and
T5 connection energy about `1.48e22`. The problematic long-path density is
therefore not caused solely by the placed T2 Jacobians. This controlled
comparison retains the Studio geometry, sources, camera and 5/8 bounce caps;
it changes path geometry when the optics are removed, so it does not isolate
the exact source of the density error.
Raising both bounce caps of the small diffuse parity fixture from 2 to 4
left its image sum essentially unchanged (`85.42` to `85.43`) and its
minimum visible strategy PDF near `0.0011`. Depth by itself therefore does
not reproduce the Studio room's extreme densities; the developed room path
geometry or its PDF accounting matters.

Camera framing is a separate constraint. Replaying the captured server photo's
actual narrow camera pose (`eye=(0,-0.2947,0.07)`, `target=(0,-0.2947,0.18)`,
FOV about 5.64°) on the native T5 fixture gave only 12 nonzero film-channel
values across 24×24 and no camera-side prism/lens events. That close reverse
optics diagnostic above used a deliberately different sensor pose and is not
evidence for the server photo framing. Replaying the existing Studio overhead
low-fill camera pose from `image-three-lasers-overhead-subdued-top`, with its
own saved fixture configuration and the gate payload, produced 342 light
roots, 1,728 camera roots, 49,380 contributing T5 tent splats,
light-side prism and lens transmissions, and a finite 24×24 image. Its
log-scaled view is at
`engine_toy/artifacts/light-table-native-worker-gate/t5-overhead-studio-diagnostic.png`.
The overhead camera looks down on the components, so zero camera-side
prism/lens events there are expected; the raw image sum is still about
`2.88e7` and the image remains noisy. These are real native probes of Studio
scene and camera declarations, not Studio-published photos.

Resolve the native estimator's units and variance against its existing
parity/oracle scenes, then attach the genuine T5 result to Studio's shutter,
HDR, status and retouch publication path.

## 2026-12-05 native T5 film sensor receipt (Codex)

Managed Spectral source is committed through
`5c8a44aaa629f23918043bb3b4ee7a5e736a8b53` on
`codex/light-table-optical-context`. Native T5 CPU and GPU connection passes
now use the tracer's configured sensor observer for their three output
channels. With no observer they retain the prior display-weight mapping. The
Studio T5 camera bridge feeds that observer from Studio's existing fixed:3
film response matrix, accepting the worker's 450/550/650 nm lane order, with
guard knots around its three band wavelengths. This makes the returned T5
image raw Studio film-channel exposure rather than display RGB. It does not
alter the optical transport bands or color characterization after exposure.

The Release `_spectral_kernels` target built. The saved three-laser Studio
fixture completed a native 24×24 three-band CPU T5 probe with 624 canonical
light roots, 1,728 camera roots, a fired flash/sensor latch, a finite nonzero
image, zero connection-record overflow, and transmitted prism and lens
events. The film-channel diagnostic is at
`engine_toy/artifacts/light-table-native-worker-gate/t5-film-camera-diagnostic.png`.
The same scene also completed in the worker's actual 450/550/650 nm lane
order, with 624 light and 1,728 camera roots, prism and lens transmissions,
and a finite image at
`engine_toy/artifacts/light-table-native-worker-gate/t5-film-worker-order-diagnostic.png`.
The focused optical/camera suites passed 9/9. A broader
`test_marble_film_response.py` run had 13 existing worker-test fixture
failures because its `SimpleNamespace` renderer lacks
`_update_prebuilt_geometry`; 59 tests passed. The image remains noisy and
its absolute intensity uncalibrated. It has not been published as a Studio
photo, and Phong/ray parity remains open.

## 2026-12-05 T5 connection storage gate (Codex)

Managed Spectral source is committed as
`9a3dc0caee4e10f8d0046231a4c93a8d2f7644d8` on
`codex/light-table-optical-context`. A 24×24, three-band camera probe of the
saved Studio fixture submitted 1,728 sensor roots against 624 canonical
light roots and completed the CPU T5 pass, but accumulated more than
17 million over-cap diagnostic connection records. The image accumulation
was separate; the overflow was in the optional per-pair record queue.

The existing native T5 connector now accepts a cold zero diagnostic-record
limit. Zero omits connection-row construction while retaining visibility,
MIS, spectral response and image accumulation. The Studio camera bridge
selects this option by default; other T5 callers retain the ten-million
record default, and can request camera diagnostics explicitly. The Release
native target built. The 25 focused Studio optical/atlas/region/camera tests
passed, and the existing CPU T5 parity fixture still produced 74,936
diagnostic connections with a nonzero image under its default setting.
The saved Studio 24×24 three-band diagnostic then completed T5 with the
same 1,728 sensor roots and reported zero connection-record overflow,
finite nonzero image values, and transmitted lens and prism events.
Its log-scaled preview remains a noisy diagnostic; publication through the
Studio photo route and calibrated Phong/ray comparison remain open.

## 2026-12-05 native Studio T5 camera receipt (Codex)

Managed Spectral source is committed as
`d1fc58883506ad2bc13e99c67e5451a73a885df5` on
`codex/light-table-optical-context`. The existing Studio T5 scene bridge now
accepts an optional Studio camera and appends a physical black sensor plane
with the native pixel-cone group in the same world frame as the registered
T2 lens and prism. It configures the native sensor image and world-space
sensor/aperture pose. The caller remains responsible for source submission,
the actual T5 latch, and image publication.

The small canonical housing test shows a camera subpath that has both an
exact-lens optical event and a hit on the upstream emitter. It also submits
both ray families, waits for the native T5 latch, and obtains a finite,
nonzero 4×4 linear image. That test exposed CPU T1/T2 completion paths that
decremented the general ray count without decrementing the matching flash
or sensor family. The native intersector and refiner now carry each existing
`color_flag` into `pipeline_finish_ray`; omitting the flag is no longer
allowed by its declaration. The Release `_spectral_kernels` target built,
and the focused optical, atlas, region and camera suites passed 25/25.

The ignored diagnostic
`engine_toy/artifacts/light-table-native-worker-gate/probe-t5-saved-camera.py`
reconstructed the actual completed Studio fixture at digest
`2f655a89d41cd92b34b418a732de070b8cba60bbe7abf6aaeaaf91840c33e15d`.
It placed an 8×8 world-space sensor between lens and gobo, looking upstream,
and sampled the fixture's canonical native emitter roots. One bounded run
submitted 624 light roots and 64 camera roots, reported transmitted events
in the exact lens and SF5 prism groups, and completed T5
(`flash_dispatched=1, sensor_dispatched=1, t5_fired=1`), and wrote a
finite nonzero linear image to `t5-saved-camera-linear.npz`. The independent
camera-stream probe yielded optical history on all 64 camera subpaths.
The first output was an 8×8 diagnostic with uncalibrated scale, not a Studio
published ray photo or Phong/ray parity result. Runs vary in path counts,
so the numbers above are a single measured receipt.
A subsequent 24×24 run with the same saved fixture and 624 canonical light
roots completed T5 with 576 camera roots, 573 nonzero image pixels and
transmitted events in both T2 groups. It saved
`t5-saved-camera-linear.npz` and a log-scaled
`t5-saved-camera-diagnostic.png` under the ignored diagnostic directory.
The enlarged PNG is a sparse red speckle pattern; it is useful for confirming
image delivery, not for assessing optical shape or brightness.

The older `tests/t5_cpu_gpu_parity.py` opaque fixture passed with relative
L2 about `1.3e-7`, but its transmissive-glass case failed with relative L2
about `0.87` before the family-accounting edit. This broader GPU parity gate
is separate from the CPU exact T2 camera receipt and remains open. The
`test_native_bdpt_work_plan.py` suite could not be collected in the workspace
Python because `camera_parametric_solver` imports PyTorch, which is absent;
no package was installed. The production Studio worker still uses its GPU
ray camera and forward T1/T2/T4 photon pass. It must dispatch this T5 route
through the existing photo ownership, shutter and HDR/status path before
the ray-image request can be considered complete.

## 2026-12-05 reciprocal lens boundary receipt (Codex)

Managed Spectral source is committed as
`27011474953744fc2524e6ab0e13d9d7f6deaa0c` on
`codex/light-table-optical-context`. The exact T2 placed-lens context now has
trigger faces at both physical end surfaces. After a successful T2 transfer,
the T1 intersector excludes only that lens context's trigger group until the
ray leaves its authored sphere; other geometry and T4 wave arenas stay live.
The conic and prism optical laws were not changed. This resolves the native
proxy re-hit measured below without relying on a special scene mesh.

The Release `_spectral_kernels` target built successfully. The canonical
housing test now launches the downstream arrival backward through the same
lens and verifies a lens-tagged hit on an upstream receiver. The affected
optical test file passed (7 tests), as did `tests/test_camera_build.py`
(2 tests), using the abstract tensor backend in the workspace Python.

The ignored `engine_toy/artifacts/light-table-native-worker-gate/probe-reversed-screen-hits.py`
replayed the saved real Studio fixture at digest
`2f655a89d41cd92b34b418a732de070b8cba60bbe7abf6aaeaaf91840c33e15d`.
One reversed forward gobo arrival passed the lens exit trigger, then the
prism trigger, and reached an upstream receiver at
`(0.008686,-0.222667,0.015383)` m with native lens and prism path bits
`128|256`. The reverse run transmitted one lens and one prism event without
absorption. This is a measured path, not a claim that every reverse sample is
reciprocal.

A fresh 128 px, 0.1 s native worker replay of that saved Studio payload
completed at `engine_toy/artifacts/light-table-native-worker-gate/image-reverse-lens-gate/`.
It produced the photo, linear exposure and UV archive through T1/T2/T4, with
4,074 caustic roots, 21 photons, gobo hits `[10,2,8]` by wavelength lane,
and prism-plus-lens hits `[9,1,7]`. The short exposure is noisy. The Studio
GPU ray camera still uses `_gpu_ray_field_prebuilt` on fixture mesh and does
not yet render through these registered T2 contexts; this receipt proves
forward photo transport and one exact reverse optical path, not Phong/ray
image parity. The preceding failed reverse-proxy experiments remain below
as the failure history that motivated this fix.

## 2026-12-05 continuation receipt (Codex)

At the opening of this receipt, the managed Spectral source was committed as
`83cc65b1a7407de43e4b76750fff531f9746cc9e` on
`codex/light-table-optical-context`; the managed Turing Studio source is
committed as `037e8ae427f7c900152f80d7d3ce6b48415717b3` on
`codex/studio-light-table-continuation`. Both managed checkouts were clean then.
The outer `engine_toy` catalogue and this record were committed separately
on `nogodsnomasters`. These are local branch receipts; review submission and
integration have not been claimed.

### Minimized-photo gobo preview and camera-path check

Managed Turing source now includes `864e1f985d81bb6151f6fcf34a612a7f10c63730`
on `codex/studio-light-table-continuation`. The completed-HDR subscriber
accepts an opt-in `allowMinimized` option for the Studio gobo UV page. The
camera toolbox and spot-adjustment callers retain the original open-photo
requirement. Closing the panel or changing the scene still clears the gobo
preview. Both changed JavaScript files passed `node --check`. The canonical
`web_export.py --skip-boards` rebuilt the isolated served page from the managed
Turing and Spectral checkouts. A browser-submitted 128 px, 0.1 s, 3-substep
native photo in the loaded `Light table three lasers` profile completed at
digest `2f655a89d41cd92b34b418a732de070b8cba60bbe7abf6aaeaaf91840c33e15d`.
The real Studio displayed the native gobo UV note after completion, retained
it when the photo panel was minimized, cleared it on Close, and restored it
after reopening and minimizing again. The tab remains open at the local
isolated Studio. This run used the saved profile lighting; it is not the
separately verified camera-routed flash exposure below.

Inspection of `camera_designer/marble_preview_worker.py` found that the placed
T2 prism and lens contexts currently drive forward caustic photons, while the
reverse camera image uses `_gpu_ray_field_prebuilt` on the fixture mesh. The
prism is absent from that mesh, so the native ray-camera image cannot yet
be cited as a view of refractive prism glass. The gobo screen-path and UV
receipts prove forward transport through the installed optics. The latest
live Studio photo is a short, noisy verification of the completed-photo link,
not a Phong/ray image parity result.

### Exact reverse-path diagnostic on the saved optical fixture

The managed Spectral checkout remains clean at
`83cc65b1a7407de43e4b76750fff531f9746cc9e`. The ignored diagnostic
`engine_toy/artifacts/light-table-native-worker-gate/probe-reversed-screen-hits.py`
rebuilds the completed Studio job's actual fixture and uses its canonical
T2 lens and prism contexts. With 4,386 native emitter roots at seed 42, one
forward receiver hit on the authored gobo triangles carried both prism and
lens flags. Its position was `(0.205524,-0.223096,0.313499)` m and incoming
direction `(0.758389,-0.004383,0.651788)`. Launching that exact arrival
backward from just before the gobo with the native reverse-optics flag (bit
64) hit the lens entrance proxy at triangle 105667, position
`(0.129404,-0.222656,0.248079)` m, and produced no reverse prism or lens
path flag. A broader geometric sweep from the gobo produced 210 lens-tagged
records and no prism-tagged records; that sweep alone is weaker because it
does not reverse known forward paths.
The native manifold counters distinguish the failure: the forward population
reported one transmitted lens event and 26 transmitted prism events; the
single reversed arrival reported 25 transmitted lens dispatches and one
absorbed lens dispatch, with no prism dispatch. Its first three receiver
records are on the same lens proxy, at bounce depths 0, 1 and 2. Thus the
reverse flag reaches the exact lens evaluator, but the outgoing reverse ray
re-enters its trigger proxy rather than clearing the lens boundary.

A trial adding an exit-face proxy to the placed lens preserved the forward
gobo hit, but the reversed ray first hit that new proxy and then repeatedly
hit the entrance proxy without reaching the prism (26 receiver records,
zero reverse optical path flags). The trial was reverted exactly. This
identifies a native reverse-entry/exit handoff gap; neither the one-face nor
the two-face trigger currently proves a refractive camera path through this
installed lens. Any camera-image integration must solve that native boundary
and validate forward behavior before it can claim T2 reverse visibility.

### Prism presentation in the real Studio

Managed Turing source for this change is committed at
`7ad28e98bb0cb1c0ecab4e426acb5511acf8e2e2` on
`codex/studio-light-table-continuation`.

The square directly under the beam crossing is the optical-block riser, not
the glass. The saved `Light table three lasers` profile was loaded in the
isolated Studio at `http://127.0.0.1:8770/marble_studio.html`; in table setup
view, a zoomed top-down frame visibly shows the triangular SF5 prism on
that square block. The separate larger square downstream is the gobo
screen. The three lasers aim from negative Z toward the prism, followed by the
plano-convex lens housing and its circular aperture, then the gobo card.

The canonical prism's three declared ground vertices and height now supply
exact planar faces to the Phong presentation. `sf5_prism_glass` is a new
catalogue row bridged from the SF5 optical record, with its preview index
checked at export against the Spectral glass catalogue. These faces are
confined to the Phong scene; the native camera fixture still sends the prism
as a T2 optical context and no prism triangle mesh. The old isolated export
was copied to `engine_toy/artifacts/light-table-preview-prism/` and exported
afresh from the managed Turing checkout. The browser first exposed a startup
failure for a station with no parts; the empty station now returns an empty
`presentationFaces` array, and the page loaded and displayed the saved rig.
The final page drew the prism; the browser console retained the first error
entry from before the repair. This establishes shape and placement in Phong,
not Phong refraction or a visible ray-camera image of the prism. The native
gobo photo and path counters below establish beam transport separately.

### Camera-routed three-laser exposure from the Studio capture

`engine_toy/artifacts/light-table-native-worker-gate/make-timed-studio-photo.py`
derives a new exposure from the actual Studio photo's saved fixture and
subject payload. It retains the exact laser, prism, lens, aperture and gobo
declarations and uses Spectral's existing `make_camera_trigger_graph` to
connect `Flash` through `rack:center` to `laser:p2`, `laser:p4`, `laser:p6`
and the Studio upper/table fill receivers `studio:6`, `studio:7`, `studio:8`.
Their named emitter materials are the real captured records 22, 23, 24 and
6, 7, 8. The profile gains for this exposure are 1 per laser, 0.10 upper
fill and 2.00 per table lamp; other room emitters are dark.

The worker's timing program split the 0.1 s shutter into 0–1 ms dark,
1–11 ms camera flash and 11–100 ms dark intervals. The three laser gains
were exactly zero, one and zero across those intervals, with the sensor
integrating during the flash and after it. The completed native job at
`image-studio-camera-routed-three-lasers/` saved a 256 px gobo-framed photo,
linear HDR and one native UV archive. Its screen-path receipt counted
`[8,1,10]` gobo hits at 450, 550 and 650 nm; all 19 crossed both prism
and lens. The UV archive has six occupied texels. The dark post-flash
interval had **zero caustic source rays**, verifying that the laser and fill
sources were quenched after the routed camera pulse. This is an end-to-end
native photo using Studio's captured scene and the canonical trigger graph.
At this first native receipt, the browser RoutingGridView had not yet been
used to submit a timed photo; the later browser receipt below closes that
step. The frame remains noisy at 0.1 s.
After these edits, 35 focused Spectral tests and 38 focused Turing tests pass.
The table setup view's Node check passes. The broader
`meowdoku_studio_scene_builder_check.mjs` still fails at its historical
`captured` hash assertion (`d331bab9…` actual, `be5f1adb…` expected), the
same mismatch recorded on the untouched branch head earlier in this report.

### Browser-submitted routed exposure

The real Studio browser's camera RoutingGridView was patched through its
existing server graph: `Flash` -> `rack:center` -> the three lasers and
`studio:6,7,8`. Firing the Phong flash displayed those six active receivers.
The browser then submitted a 128 px, 0.1 s native photo with this graph and
the captured Studio scene. The first worker attempt failed at startup because
the isolated test server's Python path omitted the managed Turing `src`
package. Restarting that server with the managed Turing and Spectral roots on
`PYTHONPATH` let the same job complete. This was a launch environment repair;
no renderer source was changed for it.

An initial completed browser exposure at digest `27ecb00260e7d187...` had
continuous room lighting after the flash. In the browser, the four other
nonzero Studio light strengths and the shop-light rack dimmer were then set
to zero, while the routed upper fill stayed at 0.10 and the table lights at
2.00. The second completed exposure is the saved job at digest
`fb6e477deeb235757bf61b1bb078ae58e0fc50ef6ef5d2258772004c8d476434`
under `engine_toy/artifacts/light-table-studio-server-state-retained/content/
users/account/1/assets/marble_photos/`. Its `status.json` reports a complete
photo, one native gobo UV archive for the flash slice, and 23 caustic photons
from 2,580 source rays during that slice. The screen-path counter is
`[8,1,7]` at 450, 550 and 650 nm, all 16 carrying both prism and lens
flags. The post-flash slice has **zero** caustic source rays and photons.
`config.json` retains the seven graph edges; `effective_config.json` gives
zero gains to both shop emitters. The Studio Phong view displays the native
gobo UV amplitude preview with an explicit uncalibrated label. The ray photo
camera is still framed on the small central subject, so its 128 px PNG is
dark and noisy; the screen-path and UV receipts, not that image alone, prove
the optical route. No resolved T4 diffraction fringe is claimed.

The separate 256 px gobo-framed native photo from the same captured Studio
fixture also gives a coordinate-level check. Its saved UV archive peaks at
texels `(103,151)`, `(123,151)`, `(141,151)` for 450, 550 and 650 nm. Mapping
those texel centers through the **authored gobo front triangles** and the
photo's saved camera pose predicts image points `(150.28,128.59)`,
`(132.09,128.59)`, `(115.73,128.59)`. The corresponding colored spot centroids
measured in `preview-000003.png` are `(149.64,128.06)`, `(131.90,127.86)`,
`(115.57,128.06)`: each coordinate differs by at most 0.73 image pixels
from its prediction.
This verifies that the native UV footprint and photographed spots agree on
the placed screen's direction, orientation and coordinates. Studio Phong
uses that UV archive as its preview texture, but this calculation does not
measure the same spots in a Phong screenshot or calibrate their brightness.

### Live Studio photo and gobo preview receipt

The managed Turing server served a retained, hash-checked fountain release on
local port 8770. In the real Studio browser, the saved three-laser optics
profile produced a completed 128 px, 0.1 s native photo at
`engine_toy/artifacts/light-table-studio-server-state-retained/content/users/account/1/assets/marble_photos/1cea7ddc102366bac5db73162ff994cf2ca145624e8a86cdb2b6e8eaa6c4cc81/`.
The worker saved `preview-000001.png`, linear HDR, and
`uv-footprints-slice-000.npz`; its status is `complete`. The native screen
path counters for that exposure are `[8,1,8]` gobo hits at 450, 550 and
650 nm, with `[8,1,7]` crossing both prism and lens. No gobo hit carries
the T4 rim-wave flag in this exposure. The UV archive has four occupied
texels across the bands. The short, low-sample photographic preview is noisy,
so it is a transport and browser-handoff receipt, not a polished photograph
or a resolved diffraction image.

The first live photo exposed a fixture-index failure: exact sphere packing
removed subject triangles before the fixture range, leaving the old fixture
offset outside the packed scene. `studio_photo_geometry.py` now shifts the
offset by the actual sphere compaction count and uses the existing mesh
append's retained-index map for UV faces. A direct replay of the saved
payload checked that both canonical gobo front triangles match the packed
native triangles, and the same browser photo completed after the repair.
The Studio viewer now reads the worker's `uv_footprint_slices[0]` receipt
as well as the original single-page field. The real archive decoded through
the existing NPZ reader with peak preview amplitude 0.0247607, and the
browser visibly displayed `Gobo: normalized native UV amplitude preview;
not calibrated irradiance.` over the live Phong scene. This verifies the
native T3 page to Phong texture handoff, not exact image parity between
the ray photo and the Phong view.

The Studio `Table setup view` initially produced a black canvas because its
camera was above the broad overlight and looked at that fixture's dark rear
housing. The setup camera now sits below the overlight and above the table
optics (`clearance: 4.5` Studio units), and the live browser displays the
complete breadboard, three laser mounts, prism riser, lens housing and gobo
card from directly above. The saved local lighting profile has upper fill at
0.10 and the two table lamps at 2.00 each, down from 0 and 6.00. The native
overhead frame below remains the separate ray-rendered top-down receipt.
The Studio camera in the short photo exposure was pointed at the subject, so
that photographic frame itself is sparse and does not frame the downstream
gobo card. Trigger routing was reset for this first browser run. The later
browser-submitted routed exposure is recorded above.

### Where the three beams travel in the setup frame

The native crossing-card rung moved the same canonical gobo screen to the
post-lens z=+0.11 m placement (world z=0.29 m). Its UV page measured the
450, 550 and 650 nm peak crossings at world x=0.1689, 0.1777 and 0.1836 m,
all at y=-0.2231 m. The corresponding native screen-path receipt counted
`[1327,190,1336]` hits through both SF5 and N-BK7, so these are measured
beam paths rather than a visually inferred line on the setup image.

The existing 100 µm `mounted-pinhole` and its declared T4 wave context were
then placed on the 450 nm path at world (x,z)=(0.169,0.29) m, between lens and
final gobo. `image-three-lasers-pinhole-violet/status.json` is a completed
five-second native Studio scene. Its last population counted seven 450 nm
gobo hits after both prism and lens, two of which also carry the T4 wave flag;
its T4 field count was nine. This establishes a full prism→lens→pinhole-wave→
gobo path through canonical hardware. The native UV archive has one occupied
450 nm texel and does not yet resolve a diffraction fringe in the picture.
The same pinhole blocks much of the 550 nm beam while the 650 nm beam clears
its mount; this is a targeted diffraction rung, not a three-beam fringe
image. The previous full scene without the pinhole remains the three-spot
refraction presentation.

The three separately mounted laser modules start at stage-relative z=-0.24,
-0.20 and -0.16 m. They are aimed at the declared triangular SF5 prism on the
small square optical-block riser at z=-0.04 m. The downstream plano-convex
lens housing sits at z=+0.07 m; its circular housing stops are the T4
apertures in this full-chain fixture. The large square card near z=+0.134 m,
x=+0.207 m is the gobo screen, not a square prism or an aperture. The native
terminal-hit receipt below confirms 721 of 722 screen hits crossed both the
prism and lens. None of those hits carries a T4 rim-wave flag, so the displayed
spots establish refraction through the installed components, not a visible
diffraction fringe.

The managed Studio Phong page now has a completed-photo subscriber that
decodes the existing status-advertised native gobo UV archive and uploads a
diagnostic RGB amplitude page to the existing shader's emission and colour UV
layers. Clearing the page restores the screen material's canonical emission.
The exported page booted and rendered in the in-app browser; a completed-photo
Phong overlay remains unverified. An isolated Meowdoku server bound to port
8768 and began its normal fountain product preparation, but HTTP requests to
that instance received empty replies during preparation, so this is not a
browser overlay receipt. `node --check`, the archive decoder gate, and the
Studio UV geometry gate passed; no Phong/ray parity claim is made.

### Overhead fill and top-down exposure

The existing Studio upper fill panel is now active in the canonical top-view
fixture at control strength 0.02; both table lights are reduced to 4 from the
earlier 18, with the other room lights off. The native worker completed the
192 px near-vertical view at
`engine_toy/artifacts/light-table-native-worker-gate/image-three-lasers-overhead-subdued-top/preview-000000.png`.
The default preview remained visually bright because its `auto99` display
normalization independently re-exposes every HDR frame. The same completed
HDR was displayed through Spectral's existing `render_linear_srgb` manual
white setting, 0.003 relative linear luminance, at
`image-three-lasers-overhead-subdued-top/preview-fixed-white-0.003000.png`.
That is a display transform of the native exposure, not a change to its
photons. The frame is a hardware setup view; the established black-background
optical frame remains the clearer proof of three gobo spots. The mounted SF5
prism is triangular on a square riser, while the large square card in the
top-down view is the downstream gobo screen. The full-chain run has only two
T4 field records, so it does not yet establish that every visible spot passed
the intended lens aperture.

A subsequent native full-chain screen-path receipt at
`image-three-lasers-screen-paths/status.json` resolves part of that question.
The last complete source population recorded 722 gobo-front hits across the
450, 550 and 650 nm lanes: `[337,42,343]`. Of those, `[337,41,343]` had both
the native prism and lens path flags; one 550 nm hit did not. No gobo hit had
the T4 wave flag, although four T4 field records occurred elsewhere in that
population. Thus the colored spots do traverse prism and lens in the native
run, but this frame does not demonstrate a T4 diffraction splash reaching the
gobo. The T4 flag denotes a rim interaction; clearing the lens's open circular
aperture is compatible with a zero T4 screen count. The screen-path counter
uses native terminal-hit records and their accumulated interaction flags;
the focused one-lens/one-screen native test now asserts its receipt.

### Gobo UV handoff toward Phong footprints

The managed Turing Studio Phong mesh uploader now binds the existing shader's
`aUv` attribute at location 3. It had previously left that attribute unset,
so all faces sampled UV (0,0). The optics station gives only the canonical
gobo card's declared front mesh triangles UV coordinates: its screen normal
and tangent set the orientation, and the actual front triangle bounds set the
domain. The staged Phong GPU readback is updated to check the additional
attribute when that transition runs.
`engine_toy/artifacts/light-table-native-worker-gate/verify-screen-uv.mjs`
checks both front triangles, full [0,1] coverage and a rotated placement;
the canonical fixture generator still completes. Its photo fixture now carries
the screen's exact two triangle indices and twelve UV values. Turing's photo
boundary compares both the triangle vertices and UVs with the placed
engine_toy mesh; `verify-photo-uv.py` checks acceptance and rejects wrong
triangles and coordinates. Spectral's existing native T3 UV accumulator now
accepts those surfaces in `trace_native_lens_photons`; the focused native test
confirms a real post-lens hit writes one per-band UV texel. The Studio photo
worker now maps fixture-relative indices through its recorded 32-triangle
subject/camera prefix, checks the actual scene vertices, and saves the
population-mean page as `uv-*.npz`. A 10 s full prism/lens/aperture/gobo run
at `image-three-lasers-full-uv-offset` completed with eight independent UV
populations, 28 nonzero per-band texels and 5,619 total front-face hits.
The timed flash run at `image-three-lasers-timed-flash-uv-1s` completed with
two separately saved integrating slices, each with four nonzero texels. The
first run without the fixture offset was empty and is retained as a diagnostic.
These pages are the native accumulator's amplitude magnitude, **not** a
calibrated irradiance estimate. The Studio browser does not yet consume them,
so there is still no Phong prism/lens image or Phong/ray parity result.
The existing authorized photo HDR route now serves only completed,
status-advertised UV archives; no separate optics endpoint was added. The
worker includes the existing native UV display weights in each archive, and
`marble_studio_uv_footprints.js` validates and decodes the real fixed:3 page
with Studio's existing NPZ reader. `verify-uv-photo-artifact.py` checks the
artifact guard, and `verify-uv-browser.mjs` decodes the actual completed page
and rejects a stale population receipt. The Phong material/texture binding
and a visible browser frame are still open.

### Three lasers through the declared SF5 prism

The canonical prism now lowers to a native planar T2 context. Its eight
triangle proxies are exact flat facets derived from the three declared base
vertices and declared height; they are transport triggers, not a new prism
shape authored by Studio. The payload carries the SF5 catalogue index for
each fixed transport lane, its rigid frame, and its geometric context sphere.
A native three-lane test sends 405, 532 and 633 nm rays through the real
machine declaration and checks downstream hits against the independent Snell
oracle within 0.2 mm. The focused Spectral suites pass 42/42, and the
engine_toy catalogue suite passes 6/6. The approved Release native build
succeeded.

The machine catalogue now has 20 entries: an optical block variant places
the prism center at the post-mounted laser axis, deriving its deck height
from both declarations. Turing's real Studio scene builder placed three
separately mounted, aimed lasers, that riser/prism, and a gobo screen. The
native worker completed the second-rung scene with one T2 prism, three T4
laser bezels, 1,848 roots, 920 receiver photon rows and three visible spots
at `engine_toy/artifacts/light-table-native-worker-gate/image-three-lasers-prism-aligned/preview-000438.png`.
An independent placed-frame SF5 calculation predicts the three screen x
coordinates as 0.240, 0.260 and 0.280 m (450, 550 and 650 nm lanes).
The camera view shows all three separated spots. Its zero T4 field records
are expected here: the aimed beams clear the bezel rims, and this rung has
no downstream aperture.

The complete Studio-built prism/lens/aperture/gobo scene also completed as
`image-three-lasers-full/preview-000145.png`. It installed one T2 SF5 prism,
one T2 N-BK7 lens, and five T4 apertures (the three laser bezels and both
housing rings), and it shows three gobo spots. The last pass had 1,848 roots,
899 receiver rows and two T4 field records. That proves the combined native
chain is live, but it is not yet a resolved diffraction splash or a Phong/ray
parity result.

For the requested setup pictures, a separate Studio fixture turned on its
existing light material rows 0, 2, 7 and 8 and rendered the wide hardware
frame at `image-three-lasers-full-fill-wide/preview-000000.png`. A later
top-down frame at `image-three-lasers-top-low-fill/preview-000000.png` turns
the overhead and background light rows off and uses only the two table lights
at 1.8 emission per RGB channel (versus 3.5 for the first wide view). These
are real Studio-builder/native-worker images, with the same optical machine
geometry as the isolated beam image. The top-down gobo is close to the image
edge; the accepted frame still shows the table setup.

The Studio flash bus was also exercised on this machine fixture. A 1 s
exposure with a 100 ms flash routes four Studio light receivers through the
existing trigger graph: their named emitter gains are zero before and after
the flash, and 3, 2, 3.5 and 3.5 during it; the three unpatched lasers stay
at gain 1. The native worker completed three exposure slices, with 174 roots
in the integrating flash slice and 48 in the following laser-only slice.
That gate uncovered a source-population mismatch when camera setup rebuilt
the timed scene from the original rather than the primed fixture. It now
uses the same primed initial configuration for that geometry update.
`image-three-lasers-timed-studio-flash-fixed/preview-000003.png` is the
integrated gate image; the wide static fill frame is the readable setup view.
Phong transport through the prism/lens and the stronger T4 interaction remain
open.

### Canonical Studio laser/lens/pinhole/screen image

The Turing Studio scene builder now gives only the declared forward laser face
the emitting material. Before that correction, the closed laser body's back
and sides launched roots away from the bench axis. The canonical exporter was
rerun into `engine_toy/artifacts/light-table-preview`: its catalogue now has
19 parts, including post heights derived from the laser, housing, and pinhole
declarations so all three optical axes meet at the same table height.

`engine_toy/artifacts/light-table-native-worker-gate/build-canonical-chain.mjs`
uses that exported catalogue and Turing's actual `buildStudioPhotoFixtures` to
place a 633 nm laser at z=-0.20 m, an f100 plano-convex housing at -0.08 m,
the mounted pinhole at +0.02 m, and the gobo screen at +0.18 m relative to the
stage origin. All other Studio light strength controls are zero. The resulting
fixture has 10,226 authored triangles and only the laser's 16 front triangles
emit. The Spectral worker prepared 1 T2 lens and 4 T4 apertures (1,310 rim
patches) and completed a full 256-row ray image at
`engine_toy/artifacts/light-table-native-worker-gate/image-canonical-chain-complete/preview-000016.png`.
Its last photon pass recorded 1,924 receiver hits from 1,832 launched roots,
1,161 T4 field records, and 2,052,194,304 bytes of three-band wave state.
The bright red screen spot is therefore a real Studio-builder/native-worker
result with the machine meshes present. The camera sits beyond the pinhole so
the narrow field of view sees the screen rather than the pinhole housing.

The browser's live Studio Phong view now registers the laser as a light.
Spectral exports a preview cone and energy scale from the named Gaussian
`RayBundleContract`; Turing applies it to samples of the laser's actual 16
forward-face mesh triangles, preserving their summed area. If all face
samples exceed the shader's 100-light array, it uses each emitter's area
centroid so every placed emitter remains represented. A browser capture of a
mounted laser illuminating the gobo card is
`engine_toy/artifacts/light-table-preview/mounted-laser-phong-spot.png`.
This Phong spot is a direct preview of the laser-to-card stage: it does not
model refracted propagation through the lens and pinhole. The full chain
image above is the native ray result.

This scene exposed a real photon-map validation error: a native root can
deposit at multiple diffuse hits, so the map's requirement `rows <= roots`
rejected the assembled machine. It now bounds rows by storage capacity and
requires a positive root count for nonempty rows. The full worker render and
the focused caustic/optical suites (10/10) pass. The 633 nm named profile is
still represented by the fixed:3 red lane at 650 nm for this image. The prism
stage is recorded above. A second canonical scene replaced the gobo screen with
the placed sensor card. Spectral now derives its `VectorBack` rectangle from
the card body's canonical front-face triangles, `sensor` declaration, and
`sensor-face` port, then applies the Studio rigid frame. The full native worker
completed `image-canonical-sensor/preview-000053.png` and wrote
`vector_events.npz`: 25,078 arrivals in 14 independent photon populations,
at the placed face with the actual 650 nm transport lane. The focused optical
suite passes 6/6. The event record is the measurement boundary for later
photon-history transforms; its current ABI does not contain OPL or phase.

### Studio worker native optical photon pass

The managed Spectral photo worker now reads validated `fixtures.optical_elements`
and lowers the placed singlets and circular apertures before exposure. A static
fixed:3 caustic pass submits the existing Studio source population to native
T1/T2/T4, uploads receiver photons to the existing GPU caustic hash, and keeps
the ordinary camera gather and area-light path. A timed fixed:3 exposure also
traces each captured light state before that interval's sensor dispatch; a
dark interval clears the photon map. The status records actual native root
counts, photon counts, T4 field records, and wave-state bytes. A circular
pinhole smaller than the 60 um patch radius now uses half its opening radius,
as required by the existing rim-region contract.

Bounded real worker gates used one test emitter, one test receiver, and the
canonical placed housing declaration. The static lens job completed at
128x128 with 30 post-lens photons from 1,026 fixed:3 roots. Adding the
canonical laser bezel installed 105 T4 patches and reserved 165,150,720
bytes of wave state. A gate with all four declared openings (laser bezel,
two housing rings, and mounted pinhole) installed 1,310 patches, reserved
2,052,194,304 bytes, recorded eight T4 field events, and completed with
34 receiver photons. These gates use simple test geometry and do not prove
the complete machine mesh occlusion or a staged Studio bench image. A
two-slice timed worker gate reported 1,026 roots and 28 photons in the
bright slice, then zero roots and photons in the dark slice. The focused
optical, caustic, atlas, native surface, and rim suites pass 27/27;
Python compilation and `git diff --check` pass. Actual laser angular-law
illumination, mesh sensor binding, Phong beam, and staged prism/gobo photos
remain open. The fixed:3 red transport lane is 650 nm, not the HeNe 632.8 nm
centre, so these photo gates are band-lane evidence only.

### Placed physical T4 aperture lowering

The managed Spectral checkout now lowers each canonical Studio circular
`apertures` declaration with its matching `context_spheres` record and the
same body's machine mesh. The mesh supplies the material assembly's actual
outer radius; the declaration supplies opening, axis and thickness; the
catalogue body's optical material feeds `LivePhysicalAperture`. In a rotated
frame, the real 633 nm laser bezel resolves to a 2 mm opening, 1 mm thickness,
4.5 mm outer radius and black anodized material. The housing's two rings and
the mounted pinhole also lower to their canonical dimensions and materials.
The existing `stop_rim_wave_regions` and `wave_context_nodes` compile the
placed circumference into edge-aligned T4 patches through the optical graph.
For the laser at a 60 um patch radius, that is 105 patches. Native graph
installation with the existing T4 ABI succeeds, and a ray crossing one patch
produces a field record. The combined optical, caustic, atlas, native surface
and rim suites pass 27/27. This is a placed aperture/graph proof, not yet a
worker photo or a complete staged bench. Patching every millimetre
scale ring has a substantial cold arena allocation and needs bounded resource
verification before the worker installs complete bench scenes.

The resource check exposed a native default cost: with `wave_cohort_lanes=32`,
the 105 laser patches reserved **1,761,607,680 bytes** of T4 state at pipeline
creation. The existing `ensure_pipeline(wave_cohort_lanes=1)` contract keeps the
same complete one-band graph under 64 MiB; a native ray still produces a
field record. The source-population helper now installs an optional compiled
T4 graph without clearing placed T2 contexts, requests one cohort per transport
band, and reports field records, active arenas, and cold wave state. A coupled
one-band test using the canonical laser rim, the housing singlet, and a
downstream receiver verifies all three observations and emits a photon row.
The full relevant focused suite remains 27/27. Multiband and every aperture
on a full bench still require a measured resource and image run.

### Photon records and the vector measurement boundary

The existing full-scene native T5 bridge now accepts placed T2 singlets. It
appends two entrance trigger triangles per lens without changing any authored
Studio triangle or material index, then registers each exact conic payload
and its geometric context sphere on the native tracer. A packed-scene test
using the canonical housing declaration, a real native material buffer, and
an opaque receiver verifies lens completion, first post-lens photon conversion,
and `VectorBack` acceptance from the receiver's front face. The optical
element, caustic and atlas regression suites pass 13/13. This proves the
bridge contract; the Studio photo worker still has to dispatch that path.
The source-population helper now submits each existing Studio `SourceRec12`
root once to that bridge with amplitude squared equal to its emitter beta,
drains native records while the pipeline runs, and produces photon rows from
the completed-lens receiver strikes. The packed-scene test replays a root
through this helper and compares its receiver point with the direct native
trace. It still requires band-center frequency agreement; the Studio worker
has not yet called the helper or installed the declared T4 apertures.

The native CPU record now carries the completed T2 context bit and a separate
non-delta-path bit. The first eligible receiver strike after the lens can be
converted to Studio's existing 12-float caustic photon record, preserving the
receiver material, arrival point and direction, source frequency, and native
amplitude-derived flux. The existing `CausticPhotonMap` can upload these rows
to its camera-gather hash. Its normal GPU photon rebake still uses the same
hash builder. A frequency guard refuses to label a root as one wavelength if
T2 refracted it using another spectral lane. The focused declaration, native
surface, and caustic tests pass (13/13); the frequency guard's focused suite
passes (8/8). This is a record/ingress contract, not yet a Studio photo job.

The originating commits clarify the later context-boundary design:
`8cdba76` defines the sensor card's front face in the machine mesh and
`22b78a7` makes `VectorBack` record Studio caustic arrivals on a declared
plane with position, direction, wavelength, power, and independent population.
The current `VectorBack` receives photon rows from Studio's caustic map;
the placed `sensor` declaration is preserved through Turing, but the Spectral
worker does not yet instantiate that back from the card's mesh. T1 context
spheres mark transport transitions, while the sensor face supplies the
measurement surface for later smoothing of photon histories. Existing photon
rows omit OPL and phase, so a phase-aware optic transform still needs a
boundary-history record rather than an inferred phase from the sensor image.

### Canonical Studio singlet lowering

Managed Spectral checkout 18 now reads placed Studio `optic` and
`context_spheres` records into the existing exact `CompoundLens` T2 payload.
It uses the N-BK7 glass catalogue for every requested spectral lane, keeps
the machine part's +Z flow and rigid placement, handles both convex-first
housing and flat-first lamp prescriptions, and retains the declared geometric
sphere. Tests generate the records from the real `engine_toy` machines and
their Studio catalogue bridge: both singlets pass the exact local ray oracle.
The adapter now generates the two native entrance proxy triggers and
registers their parametric group with the declared sphere. A ray through the
real housing declaration, offset from its axis at 633 nm, reaches a downstream
screen with position, direction and OPL matching the wavelength-specific
`CompoundLens` oracle. The proxy only triggers T2; it is not a rendered lens
mesh. The worker still has to put these native events into Studio's photo
transport; no Studio ray image is established by this test.

Native CPU `drain_records()` now exposes the existing `RayIntent` context
interaction flags on strike, terminal, miss and field records. The housing
test confirms the proxy strike precedes the completed-lens flag and the
downstream screen strike carries it. This gives the Studio photon handoff an
explicit post-lens classification. The approved Release target rebuilt and
five focused context tests pass. These flags mark completed transfers; they
do not yet constitute per-boundary photon-history records or a footprint.

### Placed exact-lens graph artifact

Managed Spectral checkout 18 now lets the existing
`compile_compound_lens_graph` carry a rigid `origin_m` and `axes_world` into
its T2 payload, using `CompoundLens.build_native_payload`. The unplaced
camera path still emits its original payload. The mechanical assembly now
resolves a lens holder's front/back/center/stop datum to a rigid frame for
nonrail placements and compiles matching world-space graph ports. Its original
+X centerline path retains the translated prescription and unchanged payload.
The +Z assembly test checks the holder datum, exact T2 payload, and ports
together. The full optical chain and transport graph suites pass (37/37) with
the abstract tensor backend. Studio still needs the declaration installer and
a ray photograph.

### Vector sensor declaration carried through Studio

Reading the originating commits exposed that the `sensor-card` declaration
from outer `8cdba76` was omitted by Turing `be0fc375c`'s `optical_elements`
packer. Managed Turing checkout 18 now includes `sensor` with the other
canonical part declarations, and its photo validator checks the same exact
catalogue value. The focused upload test includes the real sensor card and
passes; the changed JS module passes `node --check`. This preserves the mesh
sensor's identity in a Studio photo job. The Spectral worker does not yet
turn that declaration into a `VectorBack` measurement.

### Embedded T2 context and boundary-history update

Managed Spectral checkout 18 now registers `SCALE_CONTEXT_KIND_PARAMETRIC_LENS`
as a CPU exact-conic context. Pipeline creation binds the context's PLENS
payload to one matching parametric triangle group whose proxy intersects its
sphere. T1 crosses the sphere before the proxy, T2 still refines the existing
exact conic, and T1 carries the exiting ray's OPL and complex amplitude onward.
A +Z lens with an interior T4 stop reaches the downstream screen; the
identity, +Z and 45-degree context crossings match the local lens oracle.
The approved Release target built and 11 focused native tests pass. These
edits are uncommitted; Studio still does not install the contexts.

The owner identified vector mesh sensors as relevant to later transforms
learned from photon history. The originating commits were read: Turing
`be0fc375c` (Studio optics station), outer `8cdba76` (the machine part and
sensor-card declarations), and Spectral `22b78a7` (`VectorBack`). The card's
sensor is its actual meshed front face. `VectorBack` records caustic photon
arrival position, direction, wavelength, power and independent population
on that face, but presently receives terminal sensor arrivals and has no OPL
or complex phase field. Context sphere crossings are transport boundaries;
vector sensor samples are the existing measurement model for the future
photon-history tuning. Do not collapse the two or claim a boundary-history
record exists yet.

### Native exact-lens frame update

Managed Spectral checkout 18 now appends a checked rigid-frame trailer to
the canonical PLENS conic/spectral payload through
`CompoundLens.build_native_payload`. CPU T2 transforms an incoming world ray
into the lens's local +X prescription, runs the existing exact conic evaluator,
and returns its ray and per-surface optical events in world coordinates. An
interior T4 stop uses the same local frame when it checks its arena. Framed
payloads refuse GPU pipeline creation until that shader path has matching
frame support. A native regression compares the exact result with
`CompoundLens.trace` in identity, +Z table, and 45-degree frames, including
the combined T1/T2 phase at a downstream surface; the payload
test refuses mirrored and nonfinite axes. The Release module rebuilt and the
frame, phase, OPL, and existing lens/T4 cases pass together (10 tests).
These are uncommitted CPU T2 steps. A framed lens is not yet an embedded T2
context, and the Studio worker has not installed it.

### Native T1 OPL and phase update

Managed Spectral checkout 18 now uses the T2/T4 positive phase sign in both
CPU T1 propagation sites. Pipeline T1 adds the authored region's real index
times segment length to `RayIntent.path_len`, using the resolved spectral lane
or the fixed-band reference lane. A single-band native test first reproduced
the erroneous 0.002 m geometric record inside a 1.5-index region and then
passed with 0.003 m OPL and the corresponding phase. The Release native target
rebuilt with one compiler job; the OPL, free-space phase, and four existing
forward/reverse exact-lens/physical-aperture cases pass together (6 tests).
These edits remain uncommitted. The broader OPL audit, arbitrary-frame T2
context, and Studio installation remain open.

### Later photo-boundary update

Managed Turing checkout 18 now also validates and carries
`fixtures.optical_elements` into the photo job config. Each part/body/kind
declaration must equal `engine_toy/studio_parts.py`'s catalogue entry; every
placed part's declarations must be complete, and its entries must share one
proper rigid frame. The same test uses the real plano-convex housing and
633 nm laser declarations; altered, missing, and crooked records are refused.
`tests/test_meowdoku_marble_photo.py` passes **33/33**. This is an
uncommitted server-boundary step. The Spectral worker still does not install
the optical records, so there is still no lens/aperture ray result.

The Turing review below **landed** as `f8cfea64f524dabc147300992391afe65361594a`
(PR 1787). The live Turing checkout was left untouched: it is dirty, behind
the landed revision, and supplies the currently running Meowdoku servers.

- Managed Turing checkout 18, branch `codex/studio-light-table-continuation`:
  `web_export.py` now copies `marble_optics_station.js` and
  `marble_table_setup_view.js`; an export-contract test asserts both. These
  edits are **uncommitted**. Five focused export tests pass. An isolated real
  `web_export.py --skip-boards` export contains all 17 `lightTableParts` and
  both modules. The board index and Wasm shell were copied from the existing
  live build only for this isolated browser preview.
- The isolated Studio page booted. Its optics station placed `p1` post on the
  product table and a 633 nm `p2` laser on that post. The page's own Phong PNG
  capture is at `engine_toy/artifacts/light-table-preview/mounted-laser-phong.png`.
  It shows the hardware, not a projected beam or illuminated spot. No ray
  photograph was taken; the static preview has no photo-job API.
- Managed Spectral checkout 18, branch `codex/light-table-optical-context`:
  its existing `_spectral_kernels` target built successfully in Release with
  one compiler job, AVX2, a 420 s timeout, and Eigen from the real fftfree
  tree. The existing forward one-band exact-lens/physical-aperture T4 test
  passed. No Spectral source has been changed. This establishes a native
  baseline, **not** a light-table T2 context or a Studio ray result.
- At the first check, `optical_elements` stopped at Turing's `marble_photo.py`
  fixture validation. The later photo-boundary update above now carries
  those declarations; Spectral's `marble_preview_worker.py` still does not
  install them. The +X-only PLENS refiner, context
  ordering, OPL/phase mismatch, and footprint transfer remain the plan's
  native work. Do not call the current thin-lens context the T2 singlet.

The earlier status, checks, and next-step list below are historical receipts
from the original handoff; their open-review and no-picture statements have
been superseded by this dated update.

Studio is the presentation engine for every finished image, in Phong, in ray
tracing, or both (owner, 2026-12-05). The light table enters Studio as an
*optics station*: missing pieces added to Studio's existing objects, not a new
engine or a separate job writer. This file says what exists, where it is,
what was checked, and what comes next.

## Where the work is

| Repository | Branch | Commit | State |
|---|---|---|---|
| turing (SpeakToMe checkout 17) | `claude/studio-light-table` | `be0fc375c166587b1f0dc32bf828faab9a371482` | Review `b86b6b26cf5e4802a58eea0e5bdf138e` open against `main`; branch deleted when it lands |
| nogodsnomasters (this repo) | `nogodsnomasters` | `0aa0dc2` (engine_toy) | Pushed with this report |

Checkout folder:
`C:/dev/Powershell/srv/state/content/checkouts/17/turing/claude__studio-light-table`.
Edit it only through the SpeakToMe checkout tools (`checkout_edit`,
`checkout_commit`); plain git there fails with "dubious ownership".

## The owner's direction (verbatim where it binds)

- "studio ... is the engine that's going to be used for any and all finished
  presentation of image in phong or in ray tracing or in some combination ...
  do it the way it is already done we are just adding missing pieces, an optics
  station ... the little laser glows in phong and it glows in ray traced photos
  of the scene"
- "there is already a trigger sequencer next to the product stage table you
  can use for supply of signal to the bench and the house lights and the
  flashes" (the stage programmer desk and its camera trigger grid)
- "in doing this you are implicitly responsible for making the union between
  machine sim object definitions and the marble studio objects"
- Earlier, still binding: optics in Studio are T2 parametric (no invented lens
  or prism tessellation); no REST for this, code goes into Studio; lasers fire
  on the camera software's trigger timing, Studio lights on the flash; no
  native builds without approval.

## The union: one part definition, two consumers

engine_toy `light_table_parts.LIGHT_TABLE_PARTS` is the only definition of a
light-table part. Studio holds no dimension, material or declaration of its
own.

- `engine_toy/studio_parts.py` exports every part as a Studio object
  (`SCHEMA = engine_toy.light-table-studio-parts.v1`, metres, Y up, origin on
  the contact face):
  - `triangles`: engine_mesh's own mesh of the machine graph, with the body
    each triangle belongs to. Vertices rounded to 1e-9 m (keeps the 12.7 um
    foil exact), normals to 1e-5. The catalogue is about 1.6 MB.
  - `bodies`: every graph node and every drawn member edge: identity, role,
    machine material, the Studio catalogue material the bridge declares, and
    the node declarations (`emitter`, `optic`, `apertures`,
    `context_spheres`, `screen`, `sensor`, `optical_axis`, `drawn_by`).
  - `ports`: every declared port (ground anchor, `fixture-mount`, `deck`,
    apertures, contacts).
  - `VARIANTS`: parameter values the Studio chooses from, one entry per value:
    the three laser profiles (`laser_633nm_HeNe`, `laser_532nm_green`,
    `laser_405nm_violet`) and `optical-housing/plano-convex-f100`.
  - A meshed body whose material has no Studio record is refused. Add the
    record to `studio_materials.BRIDGE` first.
- `engine_toy/studio_materials.py`: `black_anodize`, `aluminum_mirror` and
  `blackened_steel` now name their Studio records (previously `None`).
- turing `examples/meowdoku/material_catalog.py`: those three rows appended
  as `BENCH_HARDWARE`, each the bridge's `transport_row` of the optical record.
  `web_export.register_material_catalog` registers them after every older row
  through the declared tuple, so saved material IDs do not move.
- turing `examples/meowdoku/web_export.py` writes
  `assets["lightTableParts"] = studio_part_catalog()`. engine_toy is found
  beside the turing repository (`parents[3]`, the scroller.py rule).

## Studio side (turing `examples/meowdoku/web`)

- `marble_optics_station.js` (new):
  - `validateOpticsStation`: `{version:1, bench, parts:[{id, part, enabled,
    support: bench|table|part, mount, x, z, yaw, level}]}`, at most 32 parts,
    no mount loops; x and z are 0 on a mount.
  - `opticsCatalogue`: checks the exported catalogue; throws "re-export them
    from engine_toy (web_export.py)" when it is missing.
  - `opticsBenchLayout` / `opticsBenchFaces`: the bench is the stage
    programmer desk's twin at the front-left (steel frame, black felt top).
  - `opticsPlacements`: a part on the table stands at `TABLE_TOP_Y`; on the
    bench at the bench top; on a part, its ground anchor lands on that part's
    single `fixture-mount` or `deck` port (the `light_table_scene.port_landing`
    precedent). Yaw only.
  - `opticsStationGeometry`: faces from the machine meshes in their bridged
    Studio materials; the laser's emitting body uses its own emitter row;
    placed `elements` (optic, apertures, context spheres, emitter, screen) with
    their frames.
  - `writeOpticsEmitterRows`, `opticsEmissionRecords`, `opticsReceivers`
    (`laser:<id>`), `opticsTablePartAt` (pick for dragging).
  - `createOpticsStationControls`: bench switch, parts pile picker, "Take from
    the parts pile", per part Shown / Stands on / X / Z / Yaw / Level /
    "Return to the pile", and `placeOnTable(id,x,z)` for the setup view.
- `marble_materials.js`: `STUDIO_OPTICS_MATERIAL_BASE = 284`, 32 rows;
  `STUDIO_SCENE_MATERIAL_BASE` moves to 316. Saved layouts ending at the old
  bases (284, 316) still pass the layout check; only authored rows restore.
- `marble_studio_lighting.js` / `marble_lighting_profiles.js`: the station is
  part of the lighting profile (`opticsStation`), a Room B override root, and
  its controls sit in a new "Optics station" section of `marble_studio.html`.
- `studio_scene_builder.js`: `createStudioSceneGeometry` builds the station
  (stage group); `buildStudioPhotoFixtures` collects its faces; 
  `packStudioPhotoParts` writes the laser emitter rows, keeps them out of the
  glow scaling, adds their named emitter records, and emits
  `optics_receiver_candidates` (`laser:<id>`, `frame_gain: true`) and
  `optical_elements` (frame origin in metres).
- `marble_studio.js`:
  - loads the catalogue at boot and passes it everywhere the builder runs;
  - draws the station with the table mesh and rebuilds it on station change;
  - writes the laser rows each frame; a laser patched in the trigger grid
    follows its routed signal in the manual-flash replay, an unpatched one
    stays on;
  - texstack emit_gain init covers the optics rows;
  - adds `laser:<id>` receivers to the trigger grid;
  - table setup view: press on a part standing on the table and drag it; it
    snaps to the breadboard grid (`snapToGrid`, the grid-pitch control).
- `marble_photo.js`: routed `laser:` receivers become `trigger_emitters`.
- `marble_studio_agent.js`: the agent path uses the same catalogue.
- `marble_studio_scene_asset.js`: `optics/` is an accepted draw owner.

## Server fix (pre-existing refusal)

`examples/meowdoku/marble_photo.py` accepted only
`{material, receiver: shop:<digits>, gain}` with a Shop material. That refused
two things the page already sent: Studio-light triggers (`studio:<n>`,
`frame_gain: true`) and Shop fixtures, whose IDs are `[a-zA-Z0-9-]` strings.
It now accepts the grid's receivers: `studio:<n>`, `shop:<id>`, `laser:<id>`,
each with either a numeric `gain` or `frame_gain: true`. A `shop:` receiver
must be a Shop-cutoff material, and no other receiver may be. The worker
(`spectral-analyzer/camera_designer/marble_preview_worker.py`
`_timed_exposure_program`) already honoured `frame_gain`; it was not changed.

## Checks run (2026-12-05)

- `node --experimental-default-type=module --check` on every edited web module:
  clean.
- Optics station against the real engine_toy catalogue (scratch node check,
  not committed): 5 parts placed; the laser lands on the post at
  `TABLE_TOP_Y + 0.0762 m / unitM`; 2532 faces, every part triangle drawn
  once; the 532 nm laser row is (0, 2, 0) at level 2; gain 0 darkens it;
  receivers `['laser:p2']`; picking finds the right table part; bench-off and
  mount loops are refused.
- `tests/meowdoku_studio_scene_builder_check.mjs`: fails at the "captured"
  scene hash **identically on the untouched branch head** (pre-existing). With
  that assertion turned into a print, all four cases give the same output
  before and after this work, and the rest of the check passes.
- `tests/test_meowdoku_marble_photo.py -k "timed_shop_trigger or
  every_trigger_grid"`: 2 passed (the old Shop path and the new
  all-receivers test). Run with `C:/dev/Powershell/srv/python/python.exe`,
  `SPEAKTOME_REPO=C:/dev/Powershell/speaktome`,
  `PYTHONPATH=C:/dev/Powershell/spectral-analyzer`,
  `SPECTRAL_TENSOR_BACKEND=abstract` (the checkout has no siblings beside it).
- engine_toy `tests/test_studio_parts.py`, `test_light_table_parts.py`,
  `test_light_table_scene.py`: 41 passed.

## Not done, and why

- **No picture yet.** The full asset export (`web_export.export_assets`) and
  the Studio page need `spectral-analyzer` and `engine_toy` beside the turing
  folder. The SpeakToMe checkout layout does not have them, so `assets.json`
  was not re-exported and the page was not run. First step after landing:
  re-export the assets in the served tree, open Studio, turn on the bench, put
  a laser on a post on the table, and photograph it in Phong and in a ray
  photo.
- **Lasers are not Phong lights.** They glow (emission rows) but are not
  registered in the Phong light list: the only shapes there are area lights
  with fixed cones, which would light the room in every direction. They
  become lights with the laser's angular law (plan step 3, emitters carry
  their `RayBundleContract` law into the light list).
- **The prism is invisible in Phong.** `equilateral-prism` is `drawn_by:
  studio-optic` with no triangles. By the earlier decision Studio does not
  tessellate optics; a Phong presentation of T2 optics is still open.
- **The worker ignores `optical_elements`.** The server validator does not
  copy them yet. Next: install the placed lens as a native T2 parametric
  context (the lens kind exists natively, but its frame is fixed on the X
  axis; plan step 1b). The prism needs a native planar-face kind: **ask before
  any native build.**
- **Beam heights differ between mounts.** Post heights are machine
  parameters; the station does not yet align optical axes across parts.
- **Re-export timing.** Studio refuses to boot without
  `assets.lightTableParts`, the same way it refuses a missing material. The
  served assets must be re-exported when this lands.

## Next steps, in order

1. When review `b86b6b26` lands, re-export assets in the served tree and take
   the Phong and ray pictures of one laser on a post.
2. Rung 1 of the three-laser plan: one laser -> lens (T2) -> aperture (T4) ->
   gobo screen, placed with the station, fired from the trigger grid.
3. Worker: accept and install `optical_elements` as T2 contexts (lens in any
   frame first).
4. Laser angular law into the Phong light list; beam footprints.
5. Prism T2 kind (native build needs approval), then rungs 2 and 3.
6. Optical-axis alignment helper in the table setup view (beam heights).

## Related

- Plan: `C:/Users/alber/.claude/plans/fluffy-dreaming-acorn-of-978131fe-e6e5-473a-a93b-9b07e4f721a6.md`
- Proposed card: metered flash quench (task_f3bb507a).
- Open decision: the native T1 spread-law fix.
