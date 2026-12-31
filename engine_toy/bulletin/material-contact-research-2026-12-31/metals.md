# Contact properties (hard body / steel touching the surface), dry, room temperature
Grades: T tabulated (read from a table), M measured data read off a published figure, V vendor/datasheet, S secondary, E estimate.
"snip" = seen only in a search-result summary, the page itself was not read.
Hardness Pa = HV or HB number x 9.807e6.

| material | static | kinetic | restitution ~1 m/s | Ra (m) | hardness (Pa) |
|---|---|---|---|---|---|
| carbon-steel | 0.74 S[R] | 0.57 S[R] | 0.60 E1 | 12.5e-6 S[P] | 1.37e9 (HB 140 of 119-159) S snip[H1] |
| alloy-steel | 0.78 S[R] | 0.42 S[R] | 0.85 E1 | 1.6e-6 E2 | 3.53e9 (HB 360) S snip[H2] |
| chromoly | 0.74 E3 | 0.57 E3 | 0.70 E1 | 1.6e-6 E2 | 1.93e9 (HB 197) V snip[H3] |
| stainless | 0.60 E3 | 0.50 E3 | 0.70 M[B] Fig.31 | 0.3e-6 S snip[I] | 2.03e9 (HB 207) M[B] T8 (annealed datasheet HB 123 = 1.21e9) |
| cast-iron | 0.40 T[TB] | 0.21 S[R] (0.23) | 0.65 E4 | 12.5e-6 as cast S[P]; machined 3.2e-6 E | 2.11e9 (HB 215 of 187-241) S snip[H4] |
| aluminium | 0.61 T[TB] | 0.47 T[TB] | 0.65 M[B] Fig.23 (0.57-0.75) | 1.6e-6 S[P] | 9.74e8 (HB 99.4) M[B] T8 |
| copper | 0.53 T[TB] | 0.36 T[TB] | 0.55 E5 from [B] Fig.36; annealed 0.27 M Fig.35 | 0.8e-6 S[P] | 8.51e8 (HB 86.8) M[B] T8 |
| brass | 0.51 T[TB] | 0.44 T[TB] | 0.65 E6 proxy phosphor bronze [B] Fig.25 | 0.8e-6 S[P] | 1.18e9 (HV 120, HRB 78) S/V snip[H5] |
| lead | 0.95 S[R] | 0.95 S[R] (other column 0.5/0.3 unclear) | 0.15 E7 | 3.2e-6 E | 9.8e7 (HB 10 of 9-11) S snip[H6] |
| tungsten | 0.50 E8 | 0.40 E8 | 0.85 E9 | 0.4e-6 E | 3.43e9 (HV, low end of 3430-4600 MPa) S[W] |
| zinc (HDG) | 0.50 S[R] (zinc plated) | 0.45 S[R] | 0.55 E10 | 2.0e-6 E | 6.9e8 (DPN 70 eta) E11 |
| nickel (electroless) | 0.40 T[EN] | 0.35 E12 | 0.80 E13 | 0.8e-6 E14 | 5.4e9 (HV100 550 of 500-600) T[EN] |
| gold (hard plate) | 0.35 E15 | 0.30 E15 | 0.60 E16 | 0.2e-6 E14 | 1.62e9 (HK 165 of 130-200) S snip[H7] |
| tin (matte) | 0.40 E17 | 0.32 S snip[R2] (tin on CAST IRON) | 0.20 E18 | 0.8e-6 E | 7.8e7 (HV 8; vendors 5-27) V snip[H8] |
| anodic-oxide | 0.30 S snip[A] | 0.30 E19 | 0.65 E20 | 0.8e-6 E14 | 2.9e9 (HV 300) E21 |
| black-oxide | 0.60 E22 | 0.45 E22 | 0.60 E20 | substrate; 1.6e-6 E | substrate steel 1.37e9 E22 |
| mirror-aluminium | 0.61 E23 | 0.47 E23 | 0.90 E24 | 5e-9 S snip[F] | 6e8 film S snip[F] |

## Sources
- [TB] Engineering ToolBox, Friction coefficients, https://www.engineeringtoolbox.com/friction-coefficients-d_778.html (clean dry rows: Al/mild steel, brass/steel, cast iron/steel, copper/steel; also steel/steel 0.5-0.8 / 0.42, WC/steel 0.4-0.6, Ni/mild steel 0.64).
- [R] RoyMech table, https://www.roymech.co.uk/Useful_Tables/Tribology/coefficient-of-friction-table/ (mild/mild steel .74/.57; hard/hard .78/.42; mild steel/lead .95/.95; steel/zinc plated .5/.45; steel/cast iron .4/.21; columns flattened by extraction).
- [R2] search summary attributing tin on cast iron (kinetic 0.32) to Bowden & Tabor; not verified.
- [B] Baca, Reu, Aragon, Brake et al., "A Novel Experimental Method for Measuring Coefficients of Restitution", Sandia SAND2016-5693 (2016), https://www.osti.gov/servlets/purl/1561711 . 440C steel sphere pendulum; Table 6 yield, Table 8 hardness, Figs 23, 25, 31, 35, 36 (values read off plots, +/-0.05).
- [EN] "The Engineering Properties of Electroless Nickel Coatings" (dated 1980, rev. 1983), https://advancedplatingtech.com/wp-content/uploads/2013/10/Engineering-Properties-of-Electroless-Nickel-Coatings.pdf : friction vs steel 0.13 lubricated, 0.4 non-lubricated (static/kinetic not stated); hardness as deposited ~500-600 VHN100.
- [P] production-process roughness ranges quoted from Machinery's Handbook by https://aobosteel.com/surface-roughness-chart/ (snip): hot rolling / sand casting 12.5-25 um; cold rolling, drawing 0.8-3.2 um. The handbook table itself (31st ed., Table 1) was not read. Values here are a pick within range.
- [I] 2B finish 0.1-0.5 um: search summary (Euro Inox/IMOA and vendors); others say 0.3-1.3 um.
- [H1] A36 HB 119-159 (converted from tensile): datasheet cited in search summary (steel-grades.com / similar).
- [H2] 4340 QT 540 C ~360 HB: search summary (azom/aobosteel family).
- [H3] MatWeb 4130 normalized 870 C: HB 197, HV 207.
- [H4] pierfoundry.com/brinell-parameters, matrixiron.com/Technical.html.
- [H5] MatWeb C36000 H02 HRB 75-80; fabdigit.com HRB 78 / HV 120.
- [H6] Pb-Ca grid alloy rolled 9-11 HB (ResearchGate 280574816).
- [H7] ASTM B488 code C, Knoop 130-200.
- [H8] tin plating vendor pages.
- [W] https://en.wikipedia.org/wiki/Tungsten infobox.
- [A] https://aluminumsurface.blogspot.com/2011/02/coefficient-of-friction-between.html (plain anodize/steel 0.30).
- [F] sputtered Al films: 0.6 GPa nanoindentation; RMS 4-21 nm; thin-film-literature search summary.

## Estimate reasoning
E1 scaled by yield/hardness from [B] SS304 (HB 207, e~0.70): A36 softer, 4340 much harder (e rises with yield strength), 4130 similar.
E2 cold-drawn/turned bar or tube, within [P] 0.8-3.2 um. E3 by analogy with steel/steel rows. E4 graphite flakes add damping relative to steel of like hardness.
E5 [B] half-hard copper measured only to ~0.5 m/s (0.55-0.75); trend curve extrapolated to 1 m/s.
E6 phosphor bronze (HB 159, yield 370 MPa) measured 0.61-0.75 at 1.03 m/s. E7 lead-on-lead 0.08-0.15 quoted secondary. E8 below WC/steel 0.4-0.6 [TB]. E9 very high yield, small spheres. E10 soft zinc outer layer, pure Zn 0.2 quoted for like pairs, thin over steel. E11 AGA gives steel 159, zeta 179, delta 244, gamma 250 DPN (snip); eta 70 is recalled, not confirmed.
E12 slightly below static. E13 hard thin coating, steel substrate governs. E14 plating follows substrate finish. E15 noble film, Co-hardened, low adhesion vs steel; no value found. E16 thin over Ni/Cu. E18 bulk tin very soft, like lead; on a plated part the substrate governs (~0.6).
E17 slightly above kinetic. E19 no separate value; dry wear-through can raise it above 0.6. E20 thin conversion layer, substrate governs. E21 typical Type II figure, recalled; not found. E22 black oxide is micrometre-thick Fe3O4; dry, unoiled behaves like steel (a blog says 0.15-0.25; unreliable). E23 as bulk Al with oxide skin; a real film would scratch off. E24 glass substrate governs, nearly elastic at 1 m/s.

## Conflicts and cautions
- 304 hardness 123 HB (ASM datasheet) vs 207 HB (Sandia measured bar).
- Lead friction columns in [R] are ambiguous (0.95 vs 0.5/0.3).
- Cast iron kinetic 0.21 vs 0.23.
- Restitution depends strongly on velocity, sphere size and plate thickness; [B] scatter is +/-0.1.
- Annealed vs hard copper differ by a factor of two in restitution; C110 temper matters.
- Not consulted/obtained: ASM Handbook vol. 18, Rabinowicz, Bhushan, CRC, Goldsmith, Kuwabara & Kono, Minamoto & Kawamura. Brake et al. 2017 journal paper was not readable (too large / HTTP 403).
