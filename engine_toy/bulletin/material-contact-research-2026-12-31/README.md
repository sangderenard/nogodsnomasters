# Contact research for material_physics.SURFACES (2026-12-31)

The owner asked (2026-12-31) for the material contact profiles to be filled out, with good research, starting from the
light-table sand definition, and for rolling resistance to come from material roughness and yield.

These four notes are the research behind `material_physics.SURFACES` and `rolling_breakaway`. Four research agents wrote
them from web sources; each value carries a grade:

- T: tabulated
- M: read off a measured plot
- V: vendor datasheet
- S: secondary
- E: estimate
- `*`: seen only in a search summary

- `metals.md`: metals and metal finishes.
- `minerals.md`: glass, ceramics, building materials, quartz sand grains and nacre.
- `polymers.md`: woods, boards, papers, fabrics, polymers, rubber, paints and inks.
- `rolling.md`: the rolling-resistance mechanisms (elastic hysteresis, plasticity, roughness, sand) and measured values.

Most restitution, roughness and coating values are estimates. No measurement was found for them, and the notes say so
entry by entry. The handbooks they name as preferred were not obtained; in particular ASM Handbook vol. 18, Rabinowicz
(1995), Bhushan, Goldsmith and Kuwabara & Kono are not cited for any value. Treat every E as a placeholder for a measurement.

## Conflicts with the older `Substance.friction` field (not changed)

`Substance.friction` ("dry, against steel") predates this table and still feeds the material library's 57 numbers. Where
the research disagrees, the contact profile uses the researched value:

- aluminium: 1.05 in `Substance`, but that is aluminium on aluminium. Aluminium on mild steel is 0.61 static and 0.47
  kinetic (Engineering ToolBox).
- soda-lime glass, optical glass and quartz: 0.9 in `Substance`. Glass on metal is 0.5-0.7, and glass on glass is 0.9-1.0
  static.
- carbon steel: 0.74 matches.

Changing `Substance.friction` would change the material library's numbers, so it waits on the owner.
