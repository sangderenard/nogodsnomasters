# Blank and diagnostic bench integration

The local integration branches are named codex/blank-bench-integration in
the workspace and Nodus repositories. They start from workspace afacbd7a and
Nodus 145a996d. The live Oscilloscope reference is
studio-game/artifacts/card-diagnostics/diagnostic-bnc-policy/bench-policy.canvas,
with its matching modules and peer canvas.

| Contribution | Integration |
| --- | --- |
| Blank and Coop authoring | Blank keeps the fitted shared cabinet, Map Server, Automator, UPS and floor outlet. Coop keeps its existing A/V declarations. |
| Fitted cabinet restoration | Blank uses the fitted GPU Worker, Tensor Library, Phong renderer, Video Mixer, Game I/O and Joystick Reader. The three GPU fibers come from the authored harness. The native head uses the wired decoder and the mixer's window output. |
| Region work | Blank emits Plane and Service case through the region records in the common renderer. Nodus lays those regions and preserves auto-fuse when saving a fresh map. The FPS region editor remains unfinished. |
| Composite object work | The saved-object mount is available to map builders. The specialized Studio Spectral camera canvas belongs to the remote render participant package. |
| Diagnostic bench | The bench option adds the tone and scope instruments, separate Fabricator supply, BNC stock, readouts, panel photos and controls. Native head controls reach the fitted Automator. The work readout uses port 18824 to keep Go To on 18821. |
| Cable work | The shared exporter settles authored leads together and uses the result for jacket geometry. The bench also keeps its native BNC graph patch and its saved execution policy. |

The previous Oscilloscope test moved 753 blocks on each of four BNC paths.
The separate Signal graph test settled all 17 fitted leads. Those are reference
receipts from earlier revisions. A new combined lay must verify the BNC policy,
cabinet power, player controls, both video feeds, and save/reload on the matched
host and peer. Live re-settling of arbitrary replugged cables is still open.

See [agent map guidance](../../AGENTS.md) for the rule against graph behavior
with no authored owner. The current cabinet still needs fitted ownership
verified for Player Camera, Geometry Filter, Blueprint equipment and Object
Store. The wired Game I/O board has a fitted jack, board geometry and circuit
metadata. Its fabricated copper and physical inter-chassis pad leads remain
unverified. The known UPS K4 software bypass remains open.

## Existing live instances

The Dec. 27 read-only check found Oscilloscope on PID 47400, graph port
47674, and Signal graph on PID 109992, graph port 47675. They run different
canvases and both advance ticks. Oscilloscope has 17 canvases and Signal graph
has 14. Oscilloscope had a local player head attached during the initial check.
Both live feeds reported zero fused units. Neither saved canvas contains a
fuser keeper and neither host was started with a fuser override. The shared
Blank builder now saves its keeper with the matching source and builder paths.
That is a source change for a fresh lay. The existing processes were left in
service.

## Refabricating the default template

Blank's authored template defines its regions, rack placements, and the
connections between the installed assemblies. Resolve each placed compound
machine against the catalogue's current approved revision when refabricating,
and record the exact revisions used for that instance.

The Fabricator builds those revisions from their authored defaults, including
boards, device settings, named sockets, geometry, and internal wiring. A
refabricated instance starts with fresh runtime state. Saved player state,
existing signal queues, live links, and account sessions are supplied through
their existing separate runtime paths when applicable.

The native capsule exporter already preserves internal wires and exposes
crossings as ports, and the map loader can mount an exported capsule. The
current export command starts from a saved owner canvas. That round trip is
not a stateless fabrication path. Blank still needs its installed assemblies
exported from current authored revisions and seated through physical ports.
Play should open an instance of the qualified template. When an approved
input revision changes, regenerate the corresponding fabricated product and
validate the new template before opening it.
