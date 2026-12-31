# Contact values: mineral / glass / board materials (researched 2026-12-30)

Grades: T = tabulated (handbook/paper table or body), V = vendor datasheet, S = secondary, E = estimate.
Friction is dry, room temperature, against steel unless said otherwise. COR = hard sphere on thick body. Hardness in Pa (HV/HK x 9.807e6).

| material | static | kinetic | restitution | Ra (m) | hardness (Pa) |
|---|---|---|---|---|---|
| concrete | 0.57 T[1] | 0.45 S[2] | 0.60 S[3] (steel, ~4.2 m/s) | 2e-6 S[4] (hard trowel) | 5e8 S[5] (HV, cement paste) |
| plaster | 0.50 E | 0.40 E | 0.30 E | 4e-6 E | 1.5e7 E (cf. >=6e6 V[6]) |
| masonry | 0.60 E (0.6-0.7 brick on masonry S[7]) | 0.45 E | 0.55 E | 2e-5 E | 1e9 E |
| paver | 0.57 E (as concrete[1]) | 0.45 E | 0.60 E | 1.5e-5 E | 6e8 E |
| soda-lime-glass | 0.60 S[7] (0.5-0.7 glass on metal) | 0.45 E | 0.90 E (cf. [8]) | 3e-10 S[9] | 5.9e9 V[10] (HK0.1/20 6 GPa) |
| optical-glass | 0.60 E | 0.45 E | 0.90 E | 1e-9 E | N-BK7 5.98e9 V[11] (HK 610); SF5 4.02e9 V[11] (HK 410) |
| quartz, fused polished | 0.60 E | 0.45 E | 0.93 E | 1e-9 E | 5.12e9 V[12] (HK 522, 100 g) |
| quartz sand grain | 0.20 T[13] (grain on grain) | 0.18 T[13] (grain on grain) | 0.68 T[8] (grain on stainless, 1.7-2.4 m/s; 0.79 on granite) | 2.3e-7 T[13] (Sq 0.29 um x 0.8) | 6.0e9 T[13] (Vickers microhardness) |
| porcelain | 0.50 E | 0.40 E | 0.85 E | 3e-7 E (cf. 0.19-0.65 um S[14]) | 5.5e9 E (glaze HV 2.5-8 GPa S[15]) |
| phosphor | 0.55 E | 0.45 E | 0.50 E | 2e-6 E (grains ~8 um S[16]) | 2.2e9 S[17] (bulk ZnS, Knoop; upper bound) |
| fr4 | 0.35 E | 0.25 E | 0.60 E | 1e-6 E | 3.5e8 E (datasheet gives only Rockwell M110 V[18]) |
| nacre | 0.50 E | 0.45 T[19] (nacre on nacre) | 0.70 E | 1e-7 E (ground/polished) | 2.3e9 S[20] (Vickers); 4.4e9 nanoindentation S[20] |

## Sources
1. Rabbat & Russell 1985, J. Struct. Eng. ASCE 111(3):505-515, steel plate on cast concrete, dry 0.57 (abstract via search). https://ascelibrary.org/doi/10.1061/(ASCE)0733-9445(1985)111:3(505)
2. RoyMech table, concrete vs steel sliding 0.45. https://www.roymech.co.uk/Useful_Tables/Tribology/co_of_frict.htm
3. SAM guide, school drop test 92 cm, 0.597 (weak). https://www.samaterials.com/content/coefficient-of-restitution.html
4. Construction Canada, hard-trowel spec 1-2 um (ASME B46.1); search summary only. https://www.constructioncanada.net/refined-concrete-vs-polished/
5. Cement-paste microhardness 435-620 MPa at 100 gf; search summary, attribution to this record not verified. https://trid.trb.org/view/652733
6. Knauf Goldband, EN 13279-1 surface hardness >=6.0 N/mm2 (different indenter from HV). https://downloads.knauf.de/wmv/?id=4186
7. Engineering ToolBox. https://engineeringtoolbox.com/friction-coefficients-d_778.html (read)
8. Sandeep et al., "Experimental study on the coefficient of restitution of grain against block", Tables 2-3 (read, UCL manuscript). Glass ball on stainless 0.86, on granite 0.93; chrome steel ball on stainless 0.69, on granite 0.89-0.92; 1.74-2.43 m/s. https://discovery.ucl.ac.uk/10082944/1/Sandeep_et_al_TRS_Manuscript_Revised_COPY.pdf
9. AFM float glass RMS ~0.4 nm air side, 0.7 nm tin side; search summary, source paper not opened (candidate https://arxiv.org/pdf/cond-mat/0610875).
10. AGC Planibel TDS, HK0.1/20 6 GPa (EN 572-2), search summary. https://www.agc-yourglass.com/sites/default/files/2023-01/TDS_Planibel_0123_EN.pdf ; NGA FM05-12 gives 470-605 kg/mm2.
11. SCHOTT optical glass collection datasheets (read): N-BK7 HK0.1/20 = 610, SF5 = 410, N-SF5 = 620, N-K5 = 530. https://media.schott.com/api/public/content/38cbbe876d324e03b1881d33f3d26635
12. Corning HPFS 7980 brochure, Knoop 522 kg/mm2 (100 g). https://www.corning.com/media/worldwide/csm/documents/HPFS_Product_Brochure_All_Grades_2025_11.pdf
13. Nardelli & Coop, "The experimental contact behaviour of natural sands: normal and tangential loading", Geotechnique manuscript (read): Leighton Buzzard mu 0.18-0.22, Sq 0.293+-0.087 um, microhardness 6.0 GPa (Table 3; column layout read from text extraction). https://discovery.ucl.ac.uk/id/eprint/10056356/1/Geotechnique%20Paper_VN_MRC.pdf . Senetakis, Coop & Todisco 2013, Soils and Foundations 53(5):746-755: mean ~0.17 (quoted secondhand).
14. Porcelain stoneware AFM polishing Ra 0.65 to 0.19 um; search summary, e.g. https://www.irsm.cas.cz/materialy/cs_content/2017_doi/Rambaldi_CS_2017_0027.pdf (attribution not verified).
15. Glaze/porcelain Vickers 2.5-8 GPa, mixed studies, search summary. https://www.sciencedirect.com/science/article/abs/pii/S0272884211010005
16. Juestel, CRT phosphors, median 7.5-8 um. https://en.fh-muenster.de/ciw/downloads/personal/juestel/juestel/CRT-Phosphors.pdf (search summary)
17. Coherent ZnS datasheet page, Knoop 210-240 kg/mm2. https://www.coherent.com/zinc-sulfide.html
18. CCT Precision G10/FR4 datasheet (read): Rockwell M110; friction vs steel row blank. https://cctprecision.com/wp-content/uploads/G10_FR4-Data-Sheet.pdf
19. Stempfle & Brendle 2006, Tribology International, dry mu 0.45, wet 0.78 (abstract). https://manuscript.isc.ac/Inventory/10/1425434.htm
20. 4.41+-0.45 GPa and ~2.3 GPa (Vickers), search summary. https://www.sciencedirect.com/science/article/abs/pii/S0928493116305227 (attribution not verified)

## Conflicts and cautions
- Quartz sand: grain-grain friction 0.17-0.22 (up to 0.38 on repeated shearing) is far below bulk polished silica/glass values. It is not a steel-on-sand value.
- Quartz hardness: 6.0 GPa microindentation on grains vs 10.7-13.8 GPa nanoindentation. Use 6e9 to match the Vickers basis.
- Glass friction is very sensitive to humidity and cleanliness: glass-glass static 0.9-1.0, kinetic 0.4 [7]; glass-metal 0.5-0.7.
- Plaster and FR4 hardness are the weakest entries: no HV found.
- Restitution falls with impact speed; [8] and [3] are at 1.7-4 m/s, so 1 m/s values would be a little higher.
- Phosphor layer is a porous powder coating; bulk ZnS hardness overstates the layer.
