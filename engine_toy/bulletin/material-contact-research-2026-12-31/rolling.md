# Rolling resistance of a hard sphere on a flat: model and sources

mu_r = M/(N R) = F/N. E* is the Hertz contact modulus: 1/E* = (1-v1^2)/E1 + (1-v2^2)/E2.
Tags: [V] confirmed in a source I read; [D] derived here; [M] from memory, not checked against the book or paper; [S] search-result summary only.

## 1. Elastic hysteresis
a^3 = 3NR/(4E*); p0 = 3N/(2 pi a^2) = (6 N E*^2/(pi^3 R^2))^(1/3) (Hertz; Johnson, Contact Mechanics, 1985, ch. 4) [M]

**mu_hys = (3/16) alpha a/R**, alpha = fraction of elastic input work lost.
- [D] Work of the leading half of the Hertz pressure: M_in = integral(x p dA) = p0 pi a^3/8 = (3/16) N a.
- [V] Persson, arXiv:1008.4493 (2010), eq. (20), crediting Greenwood & Tabor: mu = (9 pi/64) alpha pa/E0, pa = N/(pi a^2), E0 = E/(1-v^2). Identical to the line above.
- [M] Book location: Johnson 1985 sec. 9.3; cylinder form mu = 2 alpha a/(3 pi R).
- Origins: Tabor 1955, Proc. R. Soc. A 229, 198 (elastic range) [V, citation]; Greenwood, Minshall & Tabor 1961, Proc. R. Soc. A 259, 480 [S].
- alpha is NOT the uniaxial hysteresis loss. Rolling fits for rubber need about twice it; Persson eq. (21): alpha = about 5.3 tan(delta) [V].

## 2. Plasticity
- First yield, circular contact: p0 = 1.60 Y (= about 2.8 k, k = Y/sqrt(3)) (Johnson ch. 6) [M]. N_y = pi^3 R^2 (1.6Y)^3/(6 E*^2).
- Shakedown, free rolling point contact: p0 = about 4.7 k = about 2.7 Y. Ponter, Hearle & Johnson 1985, J. Mech. Phys. Solids 33, 339 (about 4.68 at zero traction [S]); reproduced by the Linear Matching Method, strathprints.strath.ac.uk/6498. Line contact: 4.0 k [S]. Also Merwin & Johnson 1963, Proc. IMechE 177, 676 [S]; Johnson sec. 9.2 [M]. Below shakedown, repeated passes over one track return to elastic behaviour.
- First pass, fully plastic (Eldredge & Tabor 1955, Proc. R. Soc. A 229, 181: resistance = groove cross-section area times yield pressure; track widens and resistance falls on later passes [S]).
  [D] Only the front half of the contact carries load: N = H pi a^2/2, so a = sqrt(2N/(pi H)) (not sqrt(N/(pi H)), which is the static indentation). Moment = (2/3) H a^3, so
  **mu_pl = 4a/(3 pi R) = (4/(3 pi R)) sqrt(2N/(pi H))**, track depth a^2/(2R).
  The same result follows from H times groove area 2a^3/(3R). Rigid-plastic: no recovery, pile-up or hardening. H = about 3Y (Tabor).

## 3. Roughness
- Rigid step of height h: torque about the edge M = N sqrt(2Rh-h^2), so M/(NR) = sqrt(2Rh-h^2)/R = about sqrt(2h/R) [D]. (Horizontal force at centre height is M/(R-h).) This is a breakaway value, not the steady loss: energy is recovered on the way down except for impact and hysteresis losses. Do not use it with h = Ra as a kinetic mu_r.
- Hertz theory is hardly disturbed when sigma R/a^2 is below about 0.05 (Johnson sec. 13.5) [M].
- I found no accepted analytic mu_r(Ra). Ishikawa & Suda 1979, J. Japan Soc. Precision Eng. 45(533), 573: steel on steel pure rolling about 1e-5 whatever the roughness [S]. R. Cross 2015, Eur. J. Phys. 36, 065029, studies roughness (not read).
- DEM: mu_r is a fitted parameter. Constant torque M = mu_r R_eff N (Ai, Chen, Rotter & Ooi 2011, Powder Technol. 206, 269, review) [S]; elastic-plastic spring-dashpot (Iwashita & Oda 1998, J. Eng. Mech. 124, 285) [S]; Wensrich & Katterfeld 2012, Powder Technol. 217, 409 treats it as a stand-in for shape [M]. Cavarretta et al. 2010 (Geotechnique 60, 413 [M]) not read. None gives mu_r from Ra.

## 4. Sand and granular beds
Darbois Texier et al. 2018, EPL 123, 54005 (HAL hal-01955884) [V]: sinkage delta/R = A (rho_s/rho_bed)^(3/4) / mu_g^(3/2), A = 0.16, mu_g = grain friction; cos(phi_m) = 1 - delta/R; resultant tilt phi_c = phi_m (1 - exp(-1.5 alpha_slope/phi_m)).
[D] Onset of rolling solves x = 1 - exp(-1.5x), x = 0.58, so mu_r = about tan(0.58 phi_m).
Limits: sphere densities only 22-57 kg/m^3, sinkage larger than a grain. For steel or glass on sand it is far outside its range (predicts very deep sinkage).
Dense spheres: De Blasio & Saeter 2009; about 0.45-0.5 (glass), 0.6-0.65 (steel) on a glass-bead bed [S, aggregator, weak].

## 5. Measured values
Alaci et al. 2020, Materials 13, 5032, Table 1 [V, table text], large steel ball (paper says r = 0.03175 m; 1.25 in would be a diameter), mu_r x 1e3: steel 0.142; glass 0.117; aluminium 0.140; copper 0.598; polycarbonate 0.598; carbon composite 0.183; glass-fibre fabric on glass 1.67. (Column order as extracted; the repeated 0.598 is worth checking. Text confirms steel about 0.00015, polycarbonate about 0.0006.)
Other: steel on steel 0.002 untreated, 0.0002-0.0004 bearing parts (cited there). Steel ball on plastic ruler 0.00075 (Minkin & Sikes, Am. J. Phys. 2018, 86, 77) [S].
NOT found with a citable value: glass marble on glass, steel/glass on wood, PMMA or rubber, rolling of single quartz grains. DEM "0.3 for quartz sand" values are calibrations, not measurements.

**Check:** 131 g steel ball, R = 15.9 mm on steel: a = 51 um, p0 = 0.23 GPa (elastic), mu_hys = 6e-4 alpha. With alpha = 0.01 this is 6e-6, about 25 times below the measured 1.4e-4. So for hard pairs, hysteresis alone under-predicts; surface and interface losses dominate real measurements.

## 6. Recommendation
There is no accepted unified law. An additive engineering model (the combination is my choice, not a cited result):

mu_r = mu_0(pair, finish) + mu_hys + w * mu_pl

- mu_hys = (3/16) alpha a/R (sum over both bodies if both are lossy, each alpha weighted by its share (1-v^2)/E of compliance [D]).
- w = 0 for p0 <= 1.6 Y (first pass) or p0 <= 2.7 Y (run-in track); w = 1 when fully plastic. In between, a smooth ramp in log N (from N_y to roughly 50-100 N_y is an assumption to calibrate).
- When w > 0 use the larger of the Hertz a and plastic a for contact size.
- mu_0: calibrated residual for roughness, films, micro-slip. Start at about 1e-4 for polished hard pairs; it cannot be computed from Ra by any law I can cite.

Essential: N, R, E and v of both bodies, alpha, H (or Y). Ra is only a validity flag (sigma R/a^2) and a breakaway bound.
Dominant mechanism: rubber and soft polymers, hysteresis; steel/glass on hard steel or glass, residual mu_0; heavy or small ball on soft metal, wood or thermoplastic, plasticity on first pass (polymers also viscoelastic; wood is anisotropic); sand, sinkage (use section 4 logic or a measured value, not Hertz).
Validity ends: a/R above about 0.1; thin layers (thickness comparable to a); strongly rate- or temperature-dependent solids (need E(omega), Persson); adhesion (sub-mm or very soft); sliding or traction; high speed; loose granular beds.
