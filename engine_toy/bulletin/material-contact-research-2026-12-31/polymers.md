# Contact properties, dry against steel, room temperature (research 2026-12-30)

Grades: T tabulated (handbook/paper), V vendor, S secondary, E estimate (not measured, not found).
A dash means not meaningful. "sum" = value taken from a search-result summary; I did not open the page.
mu = static / kinetic. e = restitution, steel sphere about 1 m/s, thick bulk. Ra in metres. H in Pa. tan d = loss tangent, about 1 Hz.

| Material | mu static | mu kinetic | e | Ra m | H Pa | tan d |
|---|---|---|---|---|---|---|
| pine (SPF) | 0.50 E | 0.40 T[W4] | 0.55 E | 5e-6 S[R1] | 2.0e7 T[W5] | 0.01 along / 0.02 across; E from T[W5] |
| oak (white) | 0.50 S[ET: oak-cast iron 0.49] | 0.40 T[W4] | 0.60 E | 4e-6 S[R2] | 6.0e7 T[W5] | 0.01 / 0.02 E[W5] |
| plywood (birch) | 0.45 E | 0.35 E[W4] | 0.60 E | 4e-6 S[R3] | 5.6e7 T[W5, yellow birch] | 0.015 E |
| cork | 0.60 S[VF: 0.4-1.2] | 0.50 E | 0.60 E | 2e-5 E | 1e6 E (cell collapse) | 0.15 E |
| paper/card | 0.25 E | 0.20 S[ET: paper-cast iron] | substrate; thick card 0.4 E | 3e-6 E | - | 0.05 E |
| wool felt | 0.60 V[RF, synthetic felt] | 0.50 E | 0.2 E | 5e-5 E | - | 0.3 E |
| cotton | 0.35 E | 0.30 S[C1: 0.22-0.32]; scoured 0.7, raw 0.25 S[C2] | substrate | 2e-5 E | - | - |
| nylon carpet+pad | 0.50 E | 0.40 E | 0.15 E | 1e-4 E | - | 0.3 E |
| PVC plasticised | 0.60 E | 0.50 E | 0.6 E | 8e-7 E | 9e6 E (Shore A80, Gent) | 0.3 E |
| PVC rigid | 0.45 E | 0.40 E | 0.90 T[K] (0.92 to 0.87) | 8e-7 E | 1.2e8 V[AP] | 0.02 E |
| nylon 6/6 | 0.40 S[ET] | 0.30 E (PA6 0.22 S[P]) | 0.85 E | 1e-6 E | 1.8e8 dry V[AP]; conditioned 1.0e8 E | 0.02 dry, 0.1 conditioned E |
| polypropylene | 0.11 S[P] (see notes; suggest 0.30 E) | 0.08 S[P] (suggest 0.25 E) | 0.80 E | 8e-7 E | 8e7 E (AP column shows about 1.0e8 V) | 0.06 E |
| HDPE | 0.20 S[ET] | 0.20 S[ET]; 0.28 S[LT] | 0.80 E | 1e-6 E | 4.0e7 V[AP] | 0.07 E |
| ABS | 0.35 S[P] | 0.30 S[P] | 0.75 E | 8e-7 E | 9.0e7 V[AP] | 0.02 E |
| PMMA | 0.45 S[ET: 0.4-0.5] | 0.40 E | 0.90 E | 5e-8 E | 1.75e8 V[EV] (cast) | 0.07 E |
| polycarbonate | 0.38 S[P] | 0.34 S[P] | 0.90 E | 5e-8 E | 1.15e8 V[CO] | below 0.01 S[TA sum] |
| PTFE | 0.09 V[AP, ASTM D1894: 0.08-0.10] | 0.07 V[AP, D3702: 0.06-0.08]; ET 0.05-0.2 | 0.70 E | 1.5e-6 E (skived/machined) | 2.3e7 to 2.7e7 V[AP] | 0.08 E |
| Kapton | 0.40 E (film-film 0.63 V[DP]) | 0.35 E (film-film 0.48 V[DP]) | substrate; bulk PI 0.85 E | 3e-8 E | 3e8 E (PI composite AFM 6.5e8 S[PI]) | 0.02 E |
| neoprene/EPDM | 0.90 E | 0.70 E | 0.70 neoprene, 0.80 EPDM; E from V[LP] resilience | 2e-6 E | 4e6 to 6e6 E (Shore A60-70, Gent) | 0.2 neoprene, 0.14 EPDM; E from V[LP] |
| alkyd enamel | 0.35 E | 0.30 E | substrate | 5e-7 E (wet paint 0.4-1.6e-6 S[PF]) | 1.5e8 E | 0.05 E |
| latex paint | 0.55 E | 0.45 E | substrate | 2e-6 E | 3e7 E | 0.2 E |
| powder coat | 0.35 E | 0.30 E | substrate | 2e-6 S[PF: 1.5-3.5e-6] | 1.8e8 E | 0.03 E |
| silkscreen ink | 0.40 E | 0.35 E | substrate | 2e-6 E | 1e8 E | 0.05 E |

## Sources
- [W4] Wood Handbook FPL-GTR-282 (2021), ch. 4, "Friction Properties", p. 4-19: kinetic 0.3-0.5 for smooth dry wood on hard smooth surfaces; static generally higher. Read. https://research.fs.usda.gov/download/treesearch/62243.pdf
- [W5] Same handbook, ch. 5. Table 5-3a side hardness at 12% MC: white oak ("Oak, white - White" row) 6000 N, white spruce 1800, black spruce 2400, lodgepole 2100, jack 2500, yellow birch 5600 N. p. 5-3: modified Janka, 11.28 mm ball to half diameter. p. 5-21: log decrement "about 0.1 for hot, moist wood to less than 0.02 for hot, dry wood". Read. https://research.fs.usda.gov/download/treesearch/62244.pdf
  - Conversion: H = F / 1.0e-4 m2 (projected area of 11.28 mm ball). SPF taken as 2000 N.
  - tan d = log decrement / pi. Dry room-temperature decrement about 0.03 assumed.
- [ET] Engineering ToolBox, friction coefficients. https://www.engineeringtoolbox.com/friction-coefficients-d_778.html (read; static/kinetic often not distinguished).
- [P] Pouzada, Ferreira, Pontes, Polymer Testing 25(8), 2006, 1017-1023, mild steel: PP 0.11/0.08, PC 0.38/0.34, ABS 0.35/0.30, PA6 0.26/0.22 (static/kinetic). Seen only as search summary of https://www.scribd.com/document/696685427 ; column order uncertain.
- [AP] Angst+Pfister APSOplast "Technical Plastics Engineering Fundamentals", property tables (ISO 2039-1, ASTM D1894, D3702). Read by text extraction; column assignment inferred. https://www.angst-pfister.com/dam/jcr:078fc988-6638-4862-ab65-1a2c2ae9e56c/APSOplast-Technical-Plastics-Engineering-Fundamentals_ENG4.pdf
- [K] Meyer, Wagemann, Jackstadt, Seifried, "Material and particle size sensitivity analysis on coefficient of restitution in low-velocity normal impacts", Computational Particle Mechanics 2022, doi 10.1007/s40571-022-00471-z, sec. 6.2: 30 mm steel sphere; PVC 8 mm e 0.92 to 0.87 with rising speed (Table 3: E 1000-3500 MPa); silicone rubber 10 mm e 0.77; SAA rubber 2.4 mm e 0.68 at 0.01 m/s, lower above. Read. https://publikationen.bibliothek.kit.edu/1000144661/148635022
- [EV] Evonik PLEXIGLAS GS datasheet, H961/30, ISO 2039-1: 175 MPa (sum). https://igepa.ee/wp-content/uploads/2017/06/211-1-PLEXIGLAS-GS-XT-en.pdf
- [CO] Covestro Makrolon 2405/2858 datasheets, ISO 2039-1: 115 MPa (sum). https://solutions.covestro.com/en/products/makrolon/
- [TA] TA Instruments note, PC tan d < 0.01 at RT, 1 Hz (sum). https://www.tainstruments.com/pdf/literature/TA423.pdf
- [DP] DuPont Kapton HN data sheet, ASTM D1894 film-to-film 0.63/0.48 (sum). https://www.epectec.com/downloads/DuPont-Kapton-HN-Polyimide-Film.pdf
- [PI] AFM study of PI@GO composite, about 0.65 GPa (sum). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6403599/
- [LP] Linde Polymer article, rebound resilience at 25 C: EPDM 60-70%, neoprene 45-60%, test method not stated (sum). https://www.lindepolymer.com/the-mystery-of-compression-deformation-and-rebound-of-rubber-seals/
  - Conversion: e = sqrt(R); tan d = -ln(R)/pi (linear viscoelastic approximation, mine).
- [LT] Lube Magazine 135 (2016), dynamic: PTFE 0.10, HDPE 0.28, PP 0.26; counterface not confirmed (sum). https://www.lube-media.com/wp-content/uploads/2017/11/Lube-Tech106-PolymerTribology.pdf
- [VF] Vaz and Fortes, "Friction properties of cork", J. Mater. Sci. 1998: 0.4-1.2 on glass and steel, stress and roughness dependent (sum). https://link.springer.com/article/10.1023/A:1004315118535
- [RF] https://www.rossiniguarnizioni.com/en/synthetic-wool-felt/ 0.6 on rolled steel (sum).
- [C1] Textile Research (TiCN ball on cotton fabric) 0.22-0.32 (sum). https://journals.sagepub.com/doi/10.1177/15280837211025726
- [C2] https://textilestudycenter.com/frictional-properties/ (sum).
- [R1] spruce Ra 4.0-7.5 um, J. Mater. Process. Technol. 186 (2007) 311 (sum). [R2] sanded oak Ra 5.3 um at P120, 0.46 um at P1000; radial anatomical 2.1 um (sum; MDPI Coatings 2025 15 813 / Forests 2022 13 331). [R3] sanded birch veneer Ra 3.3 along / 5.3 um across; birch-faced plywood 11 um (sum).
- [PF] https://www.powdercoatlinekt.com/sanding-is-one-of-the-important-tasks-to-improve-the-powder-coating-effect/ and https://www.yl-polishing.com/blog/8-core-metal-surface-finishing-concepts (sum, finishing-shop guides).

## Notes and conflicts
1. Energy lost per cycle / peak stored energy is about 2*pi*tan d. That ratio, not e, is what sets rolling resistance.
2. PP friction: Pouzada 0.11/0.08 is far below the 0.25-0.4 usually quoted (LT dynamic 0.26). Recommend 0.30/0.25 (estimate).
3. PTFE: D1894/D3702 (AP) 0.06-0.10; ET gives 0.05-0.2.
4. PA66 hardness depends strongly on moisture; 180 MPa is the dry value.
5. Wood friction rises with moisture (W4: 0.5-0.7 intermediate MC).
6. Wood Janka/11.28 mm ball gives a mean pressure at deep indentation; shallow contact pressure differs.
7. Restitution is the weakest column: only PVC rigid (and two other rubbers not in the list) has a measured value read. Calvit 1967 (J. Mech. Phys. Solids 15:141) and Moysey & Thompson 2007 (doi 10.1016/j.ces.2007.03.033) likely hold polymer data; not read.
8. Polymer tan d values flagged E are recollected textbook-order magnitudes (Ferry; Ashby loss-coefficient chart), not read from them.
9. Not found: Ra for any plastic, rubber, Kapton, fabric or paper; hardness for coatings and ink.
