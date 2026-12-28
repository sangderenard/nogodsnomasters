# Machine Sim exposures

Use Marble Studio Phong for Machine Sim exposures. Use the Studio camera, lighting, scene and draw modules, with the checked-in Studio shader sources and the repository's WebGL shader export. This applies to local GPU, tiled and machine-page exposures.

## Blank and derived maps

In Nodus, “magic code” means a map relies on behavior with no authored
representation. A builder can leave a machine's tables running after its fitted
equipment disappears from the scene. That is still magic code. Follow each
stock service from its live rows and ports to the fitted machine or board,
its placement, and its declared signal and power connections. A shared
chassis can hold multiple boards. Internal implementation rows belong to
their machine and do not each need individual geometry.

When removing equipment, trace its existing rows, links and player controls.
Move any retained functions onto an authored owner with the appropriate
connections, or remove the corresponding behavior if it is no longer part of
the map. Keep the original map and graph evidence so an intentional omission
can be distinguished from a regression.

Keep shared equipment and wiring in the Blank base. A derived level such as
the diagnostic bench adds its own instruments and patches on that base.
Compare the rendered equipment, the saved graph and the player-facing controls
when updating either map. Check both the base and the derived level so a
working bench does not hide missing stock equipment.
