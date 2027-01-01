"""The physical profile of every material a part can be made of or coated with (2026-12-19).

The Studio bridge (studio_materials.BRIDGE) says how a material LOOKS (its studio record) and which structural and
electrical records it has (milspec, em_materials). Many of its materials had neither: concrete, glass, every plastic,
every fabric and paper, every paint. This module gives every bridged material a full physical profile, so a part's
material decides its mass, its wear, its friction, how it carries heat and current, and what it costs:

    SUBSTANCES   the bulk materials, each a Substance of handbook values at room temperature. A substance that has a
                 milspec or em_materials record takes its structure or its electrical values from that record, so
                 there is one source for each number.
    COATS        the finishes (enamel, paint, powder coat, galvanizing, plating, anodizing, black oxide): a coat is a
                 substance in a thickness. It wears first; worn through, the part is its substrate again.
    PHYSICS      every bridge material declared as (substance, coat): a painted door is steel with a paint coat, a
                 cable band is PVC, a LED lens is polycarbonate. Declared one by one, never guessed from a name.
    CONTACT_PROFILES  the physics profiles (2026-12-29): how a surface answers a rigid body on it (friction, restitution,
                 rolling), parallel to the material as emission profiles are parallel to its look; CONTACT_OF names them.

profile(name) returns the sixteen numbers the material library keeps per material (PROFILE_FIELDS), the substance's
own followed by the coat's thickness. Sources: ASM Handbook vol. 1-2 and MatWeb typicals for metals; ACI 318 and
handbook typicals for concrete and plaster; Wood Handbook (FPL-GTR-282) for timber; supplier datasheets for polymers;
Archard (1953) and Rabinowicz (1995) for the wear coefficients (dimensionless K, sliding against steel, unlubricated);
emissivities from the Omega and Mikron tables; prices are 2026 US small-lot stock prices per kilogram, and per square
metre for a coat.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

PROFILE_FIELDS = ("density_kg_m3", "youngs_pa", "yield_pa", "ultimate_pa", "elongation", "hardness_hb",
                  "wear_k", "friction", "conductivity_w_m_k", "specific_heat_j_kg_k", "electrical_s_m",
                  "permittivity", "permeability", "loss_tangent", "emissivity", "price")
# price: USD per kilogram for a substance, USD per square metre for a coat (applied)


@dataclass(frozen=True)
class Substance:
    label: str
    density_kg_m3: float
    youngs_pa: float
    yield_pa: float
    ultimate_pa: float
    elongation: float
    hardness_hb: float
    wear_k: float               # Archard's K: worn volume = K * load * distance / hardness
    friction: float             # dry, against steel
    conductivity_w_m_k: float
    specific_heat_j_kg_k: float
    electrical_s_m: float
    permittivity: float
    permeability: float
    loss_tangent: float
    emissivity: float
    price: float
    milspec: str | None = None  # the structural record that supplies E, yield, ultimate, elongation and density
    em: str | None = None       # the electrical record that supplies conductivity, permittivity, permeability, loss


@dataclass(frozen=True)
class Coat:
    substance: str
    thickness_m: float
    price_m2: float


def _s(label, rho, e, fy, fu, elong, hb, k, mu, kt, cp, sigma, er, mur, tand, eps, price, *, milspec=None, em=None):
    return Substance(label, rho, e, fy, fu, elong, hb, k, mu, kt, cp, sigma, er, mur, tand, eps, price, milspec, em)


SUBSTANCES: dict[str, Substance] = {
    # --- metals (structure from milspec, electrical from em_materials where those hold them)
    "carbon-steel": _s("ASTM A36 carbon steel", 7850, 200e9, 250e6, 400e6, .23, 119, 7e-3, .74, 51.9, 486,
                       1.0e7, 1, 300, 0, .28, 1.40, milspec="a36", em="steel-plate"),
    "alloy-steel": _s("AISI 4340 Q&T alloy steel", 7850, 205e9, 1080e6, 1280e6, .12, 363, 1.3e-4, .74, 44.5, 475,
                      5.0e6, 1, 300, 0, .28, 4.20, milspec="4340qt", em="steel-plate"),
    "chromoly": _s("AISI 4130 N chromoly", 7850, 205e9, 460e6, 670e6, .255, 197, 4e-4, .74, 42.7, 477,
                   5.2e6, 1, 300, 0, .28, 3.60, milspec="4130n", em="steel-plate"),
    "stainless": _s("304 stainless steel", 8000, 193e9, 215e6, 505e6, .70, 201, 1.7e-5, .78, 16.2, 500,
                    1.45e6, 1, 1.008, 0, .35, 5.50, em="stainless-steel"),
    "cast-iron": _s("Class 30 grey cast iron", 7200, 100e9, 200e6, 214e6, .005, 210, 1.5e-3, .40, 52.0, 490,
                    1.5e6, 1, 200, 0, .44, 1.90),
    "aluminium": _s("6061-T6 aluminium", 2700, 68.9e9, 276e6, 310e6, .12, 95, 1.0e-3, 1.05, 167, 896,
                    2.5e7, 1, 1, 0, .09, 5.80, milspec="6061t6", em="aluminium"),
    "copper": _s("C110 electrolytic copper", 8940, 115e9, 69e6, 220e6, .45, 50, 3.2e-3, .53, 388, 385,
                 5.96e7, 1, 1, 0, .07, 11.50, em="copper"),
    "brass": _s("C360 free-cutting brass", 8500, 97e9, 124e6, 338e6, .53, 78, 6e-4, .51, 115, 380,
                1.5e7, 1, 1, 0, .22, 9.80, em="brass"),
    "lead": _s("battery lead alloy (Pb-Ca)", 11340, 16e9, 12e6, 18e6, .50, 5, 2e-3, .50, 35.3, 129,
               4.8e6, 1, 1, 0, .28, 2.60),
    "tungsten": _s("tungsten filament wire", 19300, 411e9, 750e6, 980e6, .02, 294, 1e-5, .50, 173, 134,
                   1.8e7, 1, 1, 0, .04, 60.0),
    # --- minerals, glass and ceramics
    "concrete": _s("normal-weight concrete, 4000 psi", 2400, 25e9, 3e6, 3e6, .0001, 0, 1e-4, .60, 1.7, 880,
                   1e-4, 6, 1, .1, .92, .12),
    # A dry, loose bed of washed silica sand, as a body: Young's modulus of a loose dry sand under light load (Das,
    # Principles of Geotechnical Engineering, loose sand 10-25 MPa), no tensile strength, dry thermal conductivity and
    # specific heat (Farouki 1981), oven-dry electrical and dielectric values (quartz grains in air), emissivity of
    # dry quartz sand; bagged kiln-dried silica sand price per kilogram.
    "silica-sand": _s("dry washed silica sand bed", 1560, .02e9, 0, 0, 0, 0, 1e-2, .45, .27, 830,
                      1e-9, 2.7, 1, .01, .90, .25),
    "plaster": _s("gypsum plaster and drywall", 850, 2.5e9, 1.5e6, 1.5e6, .0005, 0, 5e-3, .55, .25, 1090,
                  1e-9, 2.5, 1, .02, .91, .45),
    "soil": _s("compacted subsoil", 1900, .05e9, .1e6, .1e6, .02, 0, 1e-2, .55, 1.5, 1480,
               1e-2, 15, 1, .3, .93, .02),
    "turf": _s("turf over topsoil", 1300, .01e9, .02e6, .02e6, .10, 0, 1e-2, .60, .9, 2000,
               5e-3, 20, 1, .4, .96, .80),
    "masonry": _s("clay brick and mortar", 1920, 14e9, 2e6, 2e6, .0002, 0, 2e-4, .60, .72, 840,
                  1e-6, 4, 1, .05, .93, .35),
    "paver": _s("concrete paver", 2300, 30e9, 4e6, 4e6, .0001, 0, 8e-5, .65, 1.4, 880,
                1e-4, 6, 1, .1, .93, .18),
    "soda-lime-glass": _s("soda-lime float glass", 2500, 72e9, 40e6, 40e6, 0, 0, 1e-5, .90, 1.0, 840,
                          1e-12, 7, 1, .01, .92, 3.00, em="glass"),
    "optical-glass": _s("N-BK7 / SF5 optical glass", 2510, 82e9, 60e6, 60e6, 0, 0, 1e-5, .90, 1.11, 858,
                        1e-12, 7, 1, .01, .92, 90.0, em="glass"),
    "quartz": _s("fused quartz", 2200, 72e9, 50e6, 50e6, 0, 0, 5e-6, .90, 1.38, 740,
                 1e-16, 3.8, 1, .0001, .93, 60.0),
    "porcelain": _s("electrical porcelain and tile", 2400, 70e9, 50e6, 50e6, 0, 0, 2e-6, .70, 1.5, 1070,
                    1e-12, 6, 1, .015, .92, 2.20),
    "water": _s("water", 998, 0, 0, 0, 0, 0, 0, .0, .60, 4182,
                5.5e-6, 80.1, 1, .157, .96, .002, em="water"),
    # --- wood and paper
    "pine": _s("kiln-dried SPF framing lumber", 420, 9.5e9, 30e6, 60e6, .01, 26, 3e-3, .45, .12, 1880,
               1e-12, 2.2, 1, .05, .90, 1.10),
    "oak": _s("white oak, quartersawn", 750, 12.3e9, 50e6, 105e6, .01, 60, 2e-3, .45, .17, 2000,
              1e-12, 2.5, 1, .05, .90, 6.50),
    "plywood": _s("birch plywood and door panel", 680, 8e9, 30e6, 45e6, .01, 40, 3e-3, .45, .13, 1880,
                  1e-12, 2.3, 1, .05, .90, 2.40),
    "cork": _s("cork board", 240, .02e9, 1e6, 1.4e6, .10, 3, 5e-2, .55, .045, 2000,
               1e-12, 1.8, 1, .05, .91, 9.00),
    "paper": _s("bond paper and card stock", 800, 4e9, 30e6, 50e6, .02, 0, 1e-1, .40, .05, 1340,
                1e-10, 3, 1, .05, .93, 1.80),
    "leaf": _s("living leaf", 700, .3e9, 1e6, 3e6, .05, 0, 1e-1, .50, .4, 3000,
               1e-3, 30, 1, .3, .97, 0.0),
    # --- textiles
    "felt": _s("wool felt", 300, .01e9, 1e6, 2e6, .30, 0, 1e-1, .60, .04, 1700,
               1e-12, 1.5, 1, .02, .95, 24.0),
    "cotton": _s("cotton fabric", 1540, 5e9, 300e6, 400e6, .07, 0, 5e-2, .50, .04, 1300,
                 1e-12, 1.8, 1, .05, .77, 12.0),
    "carpet": _s("nylon carpet on pad", 300, .005e9, .5e6, 1e6, .40, 0, 5e-2, .65, .06, 1400,
                 1e-12, 1.6, 1, .02, .95, 8.00),
    # --- polymers
    "pvc": _s("plasticised PVC (insulation, sheath)", 1350, .02e9, 10e6, 15e6, 2.5, 0, 1e-4, .45, .16, 1250,
              1e-13, 5, 1, .1, .92, 2.40),
    "pvc-rigid": _s("rigid PVC pipe and box", 1400, 3e9, 45e6, 52e6, .80, 0, 5e-5, .45, .19, 1000,
                    1e-14, 3.4, 1, .02, .92, 2.10),
    "nylon": _s("nylon 6/6", 1140, 2.8e9, 70e6, 85e6, .60, 0, 1e-5, .30, .25, 1670,
                1e-12, 3.6, 1, .02, .90, 4.80),
    "polypropylene": _s("polypropylene", 905, 1.5e9, 32e6, 35e6, 1.5, 0, 3e-6, .30, .22, 1920,
                        1e-14, 2.25, 1, .0004, .97, 2.30),
    "polyethylene": _s("HDPE", 955, 1.0e9, 26e6, 30e6, 6.0, 0, 1.3e-7, .25, .45, 1900,
                       1e-15, 2.25, 1, .0003, .97, 2.20, em="polyethylene"),
    "abs": _s("ABS", 1050, 2.2e9, 42e6, 44e6, .25, 0, 2e-5, .50, .17, 1400,
              1e-14, 2.9, 1, .01, .92, 3.10),
    "acrylic": _s("PMMA acrylic", 1180, 3.2e9, 70e6, 72e6, .05, 0, 8e-6, .50, .19, 1470,
                  1e-14, 2.6, 1, .02, .86, 6.50),
    "polycarbonate": _s("polycarbonate", 1200, 2.4e9, 62e6, 65e6, 1.1, 0, 6e-6, .38, .20, 1200,
                        1e-14, 2.9, 1, .009, .90, 5.60),
    "ptfe": _s("PTFE", 2200, .5e9, 12e6, 25e6, 3.0, 0, 2.5e-5, .05, .25, 1000,
               1e-16, 2.1, 1, .0002, .92, 22.0, em="ptfe"),
    # liquid crystal droplets in a cured polymer between two polyester carriers: the structure is the polyester's, the
    # permittivity between the crystal's two (5 across its axis, 14 along it)
    "dispersed-liquid-crystal": _s("polymer-dispersed liquid crystal film", 1300, 3.0e9, 80e6, 160e6, .90, 0, 1e-5, .35, .17, 1400,
                                   1e-10, 8.0, 1, .05, .90, 200.0),
    "polyimide": _s("Kapton polyimide film", 1420, 2.5e9, 69e6, 231e6, .72, 0, 1e-5, .40, .12, 1090,
                    1e-15, 3.4, 1, .0018, .90, 180.0),
    "elastomer": _s("neoprene / EPDM rubber", 1250, .005e9, 10e6, 15e6, 4.0, 0, 1e-3, .90, .20, 2000,
                    1e-11, 6.6, 1, .03, .94, 6.20),
    "fr4": _s("FR4 glass-epoxy laminate", 1850, 22e9, 300e6, 310e6, .02, 0, 1e-5, .40, .29, 1100,
              1e-14, 4.35, 1, .02, .90, 18.0, em="fr4"),
    "phosphor": _s("CRT phosphor on glass", 2500, 70e9, 40e6, 40e6, 0, 0, 1e-5, .90, 1.0, 840,
                   1e-12, 7, 1, .01, .90, 40.0),
    "lfp-cell": _s("LFP cell in its sleeve (effective)", 2200, 2e9, 10e6, 20e6, .05, 0, 1e-3, .50, 1.5, 1000,
                   1e5, 1, 1, 0, .90, 18.0),
    "composite": _s("unresolved composite (mixed polymer and metal)", 1600, 10e9, 50e6, 80e6, .05, 0, 1e-4, .50,
                    1.0, 1200, 1e-6, 3, 1, .02, .90, 6.00),
    "air-gap": _s("section plane (no matter)", 0, 0, 0, 0, 0, 0, 0, 0, .026, 1005,
                  0, 1, 1, 0, 0, 0),
    # --- coat substances
    "alkyd-enamel": _s("baked alkyd / appliance enamel", 1400, 3e9, 40e6, 45e6, .03, 0, 5e-4, .45, .25, 1400,
                       1e-13, 4, 1, .03, .90, 0),
    "latex-paint": _s("acrylic latex wall paint", 1300, 1.5e9, 10e6, 15e6, .10, 0, 2e-3, .50, .20, 1500,
                      1e-12, 3.5, 1, .05, .91, 0),
    "powder-coat": _s("polyester powder coat", 1500, 3.5e9, 45e6, 50e6, .05, 0, 3e-4, .40, .25, 1300,
                      1e-14, 3.5, 1, .02, .90, 0),
    "zinc": _s("hot-dip zinc", 7140, 108e9, 100e6, 150e6, .30, 70, 2e-3, .60, 116, 388,
               1.69e7, 1, 1, 0, .25, 0),
    "nickel": _s("electroless nickel", 8900, 200e9, 400e6, 700e6, .05, 500, 2e-4, .53, 60, 444,
                 1.4e7, 1, 600, 0, .11, 0),
    "gold": _s("hard gold plate", 19300, 79e9, 200e6, 220e6, .05, 130, 1e-3, .50, 318, 129,
               4.5e7, 1, 1, 0, .02, 0),
    "tin": _s("matte tin plate", 7300, 50e9, 15e6, 20e6, .50, 5, 3e-3, .60, 66.8, 228,
              9.2e6, 1, 1, 0, .07, 0),
    "anodic-oxide": _s("anodic aluminium oxide", 3200, 70e9, 200e6, 200e6, 0, 400, 1e-5, .60, 1.0, 880,
                       1e-14, 9, 1, .001, .85, 0),
    "black-oxide": _s("black oxide conversion coat", 5200, 175e9, 0, 0, 0, 0, 1e-3, .60, 5, 650,
                      1e4, 1, 1, 0, .80, 0),
    "silkscreen": _s("printed ink", 1200, 2e9, 20e6, 25e6, .05, 0, 5e-3, .50, .20, 1500,
                     1e-13, 3.5, 1, .05, .92, 0),
    "mirror-aluminium": _s("evaporated aluminium mirror", 2700, 70e9, 100e6, 120e6, .05, 30, 1e-3, .60, 237, 900,
                           3.5e7, 1, 1, 0, .03, 0),
    # handbook bulk chromium (density, modulus, heat and conductivity); strength, wear and friction are estimates
    "chromium-film": _s("sputtered chromium film", 7190, 279e9, 280e6, 280e6, .001, 112, 1e-4, .60, 93.9, 449,
                        7.9e6, 1, 1, 0, .08, 0),
}

COATS: dict[str, Coat] = {
    "appliance-enamel": Coat("alkyd-enamel", 60e-6, 18.0),
    "door-enamel": Coat("alkyd-enamel", 80e-6, 14.0),
    "wall-paint": Coat("latex-paint", 90e-6, 4.5),
    "wrinkle-paint": Coat("powder-coat", 75e-6, 16.0),
    "matte-paint": Coat("latex-paint", 60e-6, 9.0),
    "powder-coat": Coat("powder-coat", 70e-6, 22.0),
    "galvanized": Coat("zinc", 85e-6, 12.0),
    "nickel-plate": Coat("nickel", 12e-6, 45.0),
    "gold-plate": Coat("gold", 1.3e-6, 260.0),
    "tin-plate": Coat("tin", 5e-6, 20.0),
    "anodized": Coat("anodic-oxide", 20e-6, 26.0),
    "black-oxide": Coat("black-oxide", 1.5e-6, 9.0),
    "silkscreen": Coat("silkscreen", 15e-6, 6.0),
    "mirror": Coat("mirror-aluminium", 100e-9, 120.0),
    "chrome-film": Coat("chromium-film", 200e-9, 120.0),       # price: estimate, as the aluminium mirror
}

PHYSICS: dict[str, tuple[str, str | None]] = {
    "tactical-olive": ("aluminium", "powder-coat"),
    "black_matte_paint": ("carbon-steel", "matte-paint"), "black_anodize": ("aluminium", "anodized"),
    "aluminum_mirror": ("soda-lime-glass", "mirror"), "blackened_steel": ("carbon-steel", "black-oxide"),
    "chrome_mirror": ("soda-lime-glass", "chrome-film"),
    "N-BK7": ("optical-glass", None), "SF5": ("optical-glass", None),
    "FUSED-SILICA": ("quartz", None),
    "steel-plate": ("carbon-steel", None), "a36": ("carbon-steel", None),
    "concrete": ("concrete", None), "laminated-glass": ("soda-lime-glass", None),
    "electroreactive-film": ("dispersed-liquid-crystal", None), "plastic": ("abs", None),
    "stainless-sheet": ("stainless", None), "stainless-plate": ("stainless", None),
    "stainless-steel": ("stainless", None), "steel-sheet": ("carbon-steel", None),
    "galvanized-sheet": ("carbon-steel", "galvanized"), "steel-mesh": ("carbon-steel", None),
    "steel-pipe": ("carbon-steel", None), "steel-shaft": ("alloy-steel", None), "pressed-steel": ("carbon-steel", None),
    "unresolved-composite": ("composite", None), "washer-enamel": ("carbon-steel", "appliance-enamel"),
    "dryer-enamel": ("carbon-steel", "appliance-enamel"), "galvanized-steel": ("carbon-steel", "galvanized"),
    "aluminium": ("aluminium", None), "copper": ("copper", None), "cast-iron": ("cast-iron", None),
    "black_felt": ("felt", None), "painted-drywall": ("plaster", "wall-paint"), "white-stucco": ("plaster", "wall-paint"),
    "utility-plaster": ("plaster", None), "reference-gray": ("plaster", "matte-paint"),
    "pine-framing": ("pine", None), "yard-turf": ("turf", None), "garden-leaf": ("leaf", None),
    # The model uses the existing pine section data for the treated stock.
    "coop-treated-pine": ("pine", None), "coop-farmhouse-yellow": ("pine", "wall-paint"),
    "coop-run-bedding": ("soil", None), "coop-tar-gravel": ("paver", None),
    "garden-leaf-light": ("leaf", None), "garden-water": ("water", None), "water": ("water", None),
    "yard-subsoil": ("soil", None), "light-table-sand": ("silica-sand", None), "yard-paver": ("paver", None), "rear-masonry-mortar": ("masonry", None),
    "rear-masonry-0": ("masonry", None), "rear-masonry-1": ("masonry", None), "rear-masonry-2": ("masonry", None),
    "studio-oak": ("oak", None), "cork-board": ("cork", None), "bond-paper": ("paper", None),
    "studio-wall": ("plaster", "wall-paint"), "studio-sweep": ("paper", None), "darkroom-felt": ("felt", None),
    "cutaway-section-wall": ("air-gap", None), "house-plaster": ("plaster", "wall-paint"),
    "roof-shingle": ("composite", None), "pv-cell-blue": ("soda-lime-glass", None),
    "entry-door-blue": ("plywood", "door-enamel"), "garage-door-enamel": ("carbon-steel", "door-enamel"),
    "bed-linen": ("cotton", None), "bed-throw": ("cotton", None), "bath-tile": ("porcelain", None),
    "bath-porcelain": ("porcelain", None), "technical-opal-emitter": ("acrylic", None),
    "fluorescent-envelope": ("soda-lime-glass", None), "sodium-arc-envelope": ("porcelain", None), "box-blue-pvc": ("pvc-rigid", None),
    "pvc-pipe-white": ("pvc-rigid", None), "pvc-pipe-black": ("pvc-rigid", None), "pvc-pipe-grey": ("pvc-rigid", None),
    "pvc-pipe-violet": ("pvc-rigid", None), "pvc-pipe-blue": ("pvc-rigid", None), "pvc-grey-dark": ("pvc", None),
    "door-enamel": ("plywood", "door-enamel"), "door-panel": ("plywood", None), "studio-carpet": ("carpet", None),
    "acoustic-felt": ("felt", None), "lamp-leg-ivory": ("nylon", None), "lamp-shade-gold": ("cotton", None),
    "lamp-shade-amber": ("cotton", None), "card-stock": ("paper", None), "diffusion-fabric": ("cotton", None),
    "diffusion-fabric-lit": ("cotton", None), "fresnel-lens-lit": ("soda-lime-glass", None),
    "pvc-insulation": ("pvc", None), "crt-glass": ("soda-lime-glass", None), "smoked-glass": ("soda-lime-glass", None),
    "crt-phosphor": ("phosphor", None), "fr4-laminate": ("fr4", None), "beige-wrinkle-paint": ("carbon-steel", "wrinkle-paint"),
    "lcd-reflector": ("polycarbonate", None), "lcd-segment-ink": ("soda-lime-glass", "silkscreen"),
    "lamp-lens-green": ("polycarbonate", None), "led-lens-green": ("polycarbonate", None),
    "led-lens-amber": ("polycarbonate", None), "led-lens-red": ("polycarbonate", None),
    "lamp-lens-white": ("polycarbonate", None), "led-lens-green-off": ("polycarbonate", None),
    "led-lens-amber-off": ("polycarbonate", None), "led-lens-red-off": ("polycarbonate", None),
    "led-lens-blue": ("polycarbonate", None), "led-lens-blue-off": ("polycarbonate", None),
    "vrla-case": ("abs", None), "polypropylene-black": ("polypropylene", None), "battery-lead": ("lead", None),
    "lfp-sleeve": ("lfp-cell", None), "ribbon-grey": ("pvc", None), "print-silkscreen": ("paper", "silkscreen"),
    "print-pad-white": ("paper", None), "print-pad-black": ("paper", None), "print-laser": ("paper", "silkscreen"),
    "print-pencil": ("paper", "silkscreen"), "print-pad-yellow": ("paper", None),
    "lamp-lens-white-off": ("polycarbonate", None), "white-enamel": ("carbon-steel", "appliance-enamel"),
    "porcelain-insulator": ("porcelain", None), "vu-dial-card": ("paper", "silkscreen"),
    "tungsten-filament": ("tungsten", None), "orange-acrylic": ("acrylic", None),
    "orange-dyed-glass": ("soda-lime-glass", None), "nickel-plate": ("copper", "nickel-plate"),
    "gold-plate": ("copper", "gold-plate"), "ptfe": ("ptfe", None), "green-earth-screw": ("carbon-steel", "matte-paint"),
    "pvc-grey-light": ("pvc", None), "ivory-nylon": ("nylon", None), "display-screen": ("soda-lime-glass", None),
    "kapton": ("polyimide", None), "olive-drab-anodise": ("aluminium", "anodized"), "pvc-green": ("pvc", None),
    "fibre-beige": ("cotton", None), "fibre-aqua": ("cotton", None),
    **{f"cable-band-{c}": ("pvc", None) for c in ("black", "brown", "red", "orange", "yellow", "green", "blue",
                                                  "violet", "grey", "white")},
    "masking-tape": ("paper", None), "brass": ("brass", None), "tinned-copper": ("copper", "tin-plate"),
    "clear-polycarbonate": ("polycarbonate", None), "clear-quartz": ("quartz", None),
    "clear-glass": ("soda-lime-glass", None), "planned-blue": ("air-gap", None), "frosted-glass": ("soda-lime-glass", None),
    "natural-nylon": ("nylon", None), "black-nylon": ("nylon", None), "elastomer": ("elastomer", None),
    "avatar-hide": ("elastomer", None),
    "avatar-sim-tissue": ("elastomer", None),  # authored fictional soft-body game material
    "unresolved-polymer": ("abs", None),
}


# ---------------------------------------------------------------------------------------------- fluids
# A fluid's profile takes its density, viscosity and surface tension from the fluids registry (fluids.FLUIDS, one row
# per fluid the machines contain) and adds what a fluid needs beyond a leak: how stiff it is, when it boils and
# freezes, how it carries heat, and its price. Sources: IAPWS-95 for water; ISO 6743 and supplier datasheets (Shell
# Tellus S2 M 32, Mobil 1 0W-40, Dexron VI, Prestone 50/50) for the oils and coolant; ASTM D4814 for gasoline.
FLUID_FIELDS = ("density_kg_m3", "viscosity_pa_s", "surface_tension_n_m", "bulk_modulus_pa", "vapour_pressure_pa",
                "freezing_k", "boiling_k", "specific_heat_j_kg_k", "conductivity_w_m_k", "price_usd_l")


@dataclass(frozen=True)
class FluidProfile:
    fluid: str                  # the fluids registry key
    bulk_modulus_pa: float
    vapour_pressure_pa: float   # at 20 C
    freezing_k: float           # or pour point for an oil
    boiling_k: float            # or flash point's end of the distillation for a fuel
    specific_heat_j_kg_k: float
    conductivity_w_m_k: float
    price_usd_l: float


FLUIDS: dict[str, FluidProfile] = {
    "water": FluidProfile("water", 2.2e9, 2339., 273.15, 373.12, 4182., .598, .002),
    "hydraulic-oil": FluidProfile("hydraulic-oil", 1.7e9, .1, 243.15, 573., 1880., .133, 3.20),
    "engine-oil": FluidProfile("engine-oil", 1.5e9, .1, 228.15, 600., 2090., .145, 9.50),
    "gear-oil": FluidProfile("gear-oil", 1.6e9, .1, 237.15, 600., 1950., .140, 8.80),
    "transmission-fluid": FluidProfile("transmission-fluid", 1.5e9, .1, 225.15, 590., 2000., .140, 7.40),
    "coolant": FluidProfile("coolant", 2.6e9, 1300., 236.15, 379.15, 3300., .415, 3.90),
    "fuel": FluidProfile("fuel", 1.3e9, 55000., 173.15, 498., 2220., .150, .95),
}

# ---------------------------------------------------------------------------------------------- sediments and aggregates
# The ground and what landscaping brings to it: each a graded granular material. Grading (D50 and the uniformity
# coefficient Cu = D60/D10), porosity and densities from ASTM D2487 (USCS) typicals and the USDA soil survey manual;
# angles of repose and friction from Terzaghi, Peck and Mesri; hydraulic conductivity from Freeze and Cherry (1979);
# field capacity from the USDA texture tables; prices are 2026 US bulk-yard prices per tonne, delivered.
GRANULAR_FIELDS = ("d50_m", "uniformity", "porosity", "dry_density_kg_m3", "saturated_density_kg_m3", "repose_deg",
                   "friction_deg", "cohesion_pa", "conductivity_m_s", "field_capacity", "price_usd_t")


@dataclass(frozen=True)
class Granular:
    label: str
    uscs: str                   # Unified Soil Classification group
    d50_m: float
    uniformity: float
    porosity: float
    dry_density_kg_m3: float
    saturated_density_kg_m3: float
    repose_deg: float
    friction_deg: float
    cohesion_pa: float
    conductivity_m_s: float
    field_capacity: float       # volumetric water held against gravity
    price_usd_t: float


AGGREGATES: dict[str, Granular] = {
    "clay-loam-subsoil": Granular("clay-loam subsoil, compacted", "CL", 15e-6, 30., .40, 1600, 2000, 40., 28.,
                                  15e3, 1e-8, .36, 8.),
    "topsoil": Granular("screened loam topsoil", "ML", 60e-6, 20., .48, 1300, 1780, 35., 30., 5e3, 5e-6, .30, 38.),
    "concrete-sand": Granular("ASTM C33 concrete sand", "SW", .6e-3, 4.5, .35, 1650, 2000, 34., 33., 0., 2e-4, .08, 32.),
    "mason-sand": Granular("ASTM C144 mason sand", "SP", .35e-3, 2.2, .38, 1550, 1930, 33., 32., 0., 1e-4, .10, 36.),
    "pea-gravel": Granular("3/8 in rounded pea gravel", "GP", 7e-3, 1.6, .40, 1600, 2000, 32., 36., 0., 5e-2, .03, 42.),
    "no57-stone": Granular("AASHTO No. 57 crushed stone", "GP", 15e-3, 2.0, .42, 1550, 1970, 38., 42., 0., 1e-1, .02, 30.),
    "crusher-run": Granular("crusher run (dense-graded base, 21A)", "GW", 6e-3, 40., .18, 2150, 2330, 40., 45., 5e3, 1e-5,
                            .06, 26.),
    "mulch": Granular("shredded hardwood mulch", "Pt", 20e-3, 5., .70, 300, 1000, 45., 40., 0., 1e-3, .25, 55.),
    # kiln-dried washed silica sand, AFS 50-70 (the holography sand-table grade): narrowly graded rounded quartz
    "silica-sand": Granular("kiln-dried washed silica sand, AFS 50-70", "SP", .25e-3, 1.6, .41, 1560, 1970, 32., 31., 0.,
                            1e-4, .05, 160.),
    "clay": Granular("pond liner clay (bentonite-amended)", "CH", 2e-6, 20., .45, 1450, 1900, 30., 20., 30e3, 1e-10,
                     .42, 70.),
}

# The bridge materials that ARE a fluid or a granular bed (their surface is drawn; this is what they are underneath).
FLUID_OF = {"water": "water", "garden-water": "water"}
GRANULAR_OF = {"light-table-sand": "silica-sand", "yard-subsoil": "clay-loam-subsoil", "yard-turf": "topsoil", "yard-paver": "concrete-sand",
               "rear-masonry-mortar": "mason-sand"}


# ---------------------------------------------------------------------------------------------- contact profiles
# The PHYSICS PROFILE database: how a material answers a rigid body resting, sliding, rolling or landing on it. It is
# parallel to the material record, as the emission profiles are parallel to the look (spectral-analyzer
# material_db.EmissionProfileDatabase): a material names its contact profile in CONTACT_OF, and the rigid-body laws read
# the profile's numbers, never a number typed at a call site. The fields are those the contact laws read (Studio's
# subject `mechanics.contact`, the fountain's species): Coulomb friction, static for the stick test and kinetic for
# sliding, the normal restitution, and the rolling resistance, each dimensionless and in [0, 1].
#
# A granular bed's friction is DERIVED from its own internal friction angle (AGGREGATES, one source for the number):
# a solid on sand slides at the interface friction angle delta = ratio * phi. Potyondy (1961, Geotechnique 11(4)
# 339-353), dry sand: smooth steel delta/phi = 0.54, rough steel 0.76. Kinetic friction is the smooth ratio (a finished
# part's base sliding), static the rough ratio (a base seated into the bed). Restitution of a hard body landing on loose
# dry sand is near zero (the bed takes the energy). Rolling resistance on loose dry sand, from the off-road range
# 0.1-0.3 (Wong, Theory of Ground Vehicles), its low end for a small hard roller.
CONTACT_FIELDS = ("static_friction", "kinetic_friction", "restitution", "rolling_resistance")


@dataclass(frozen=True)
class ContactProfile:
    label: str
    static_friction: float
    kinetic_friction: float
    restitution: float
    rolling_resistance: float


def _on_granular(key: str, static_ratio: float, kinetic_ratio: float, restitution: float,
                 rolling_resistance: float) -> ContactProfile:
    """A solid's contact on a granular bed: its friction from the bed's internal friction angle."""
    from math import radians, tan
    g = AGGREGATES[key]
    return ContactProfile(f"a solid on {g.label}", tan(radians(static_ratio * g.friction_deg)),
                          tan(radians(kinetic_ratio * g.friction_deg)), restitution, rolling_resistance)


# ---- SOLID SURFACES (2026-12-31). The surface a hard body touches, per substance: dry friction against steel (static, kinetic),
# the restitution of a hard steel sphere landing on a thick body of it at about 1 m/s, the surface roughness Ra of the material as it
# is supplied and used, and its indentation hardness H (Vickers, Knoop, Brinell or ball indentation, converted to a pressure; None
# where an indentation hardness has no meaning: fabrics, felt, carpet, paper). A coat's restitution is None: a thin coat's bounce is
# its substrate's. Every value carries its source and grade in ``source``: T tabulated (read from a table), M read off a measured
# plot, V vendor datasheet, S secondary (a page quoting a handbook), E estimate (reasoned, no measurement found); "*" marks a value
# seen only in a search summary. The research with full references: bulletin/material-contact-research-2026-12-31/.
@dataclass(frozen=True)
class Surface:
    static_friction: float
    kinetic_friction: float
    restitution: float | None
    roughness_ra_m: float
    hardness_pa: float | None
    source: str
    body: str | None = None     # a surface that is not itself a substance (a natural grain's): the substance whose bulk it has


_ET = "Engineering ToolBox friction table"
_RM = "RoyMech friction table"
_SANDIA = "Baca, Reu, Aragon, Brake et al., SAND2016-5693 (440C sphere)"
_WH = "Wood Handbook FPL-GTR-282"
_AP = "Angst+Pfister APSOplast tables"
SURFACES: dict[str, Surface] = {
    # metals and their finishes
    "carbon-steel": Surface(.74, .57, .60, 12.5e-6, 1.37e9, f"mu S {_ET}; e E; Ra S* hot-rolled plate; H S* HB 140"),
    "alloy-steel": Surface(.78, .42, .85, 1.6e-6, 3.53e9, f"mu S {_ET}; e E (hardened); Ra E ground; H S* HB 360"),
    "chromoly": Surface(.74, .57, .70, 1.6e-6, 1.93e9, "mu E (as carbon steel); e E; Ra E machined; H V* HB 197"),
    "stainless": Surface(.60, .50, .70, .3e-6, 2.03e9, f"mu E; e M {_SANDIA}; Ra S* 2B sheet; H M HB 207 ({_SANDIA})"),
    "cast-iron": Surface(.40, .21, .65, 12.5e-6, 2.11e9, f"mu T/S {_ET}; e E; Ra S* as cast; H S* HB 215"),
    "aluminium": Surface(.61, .47, .65, 1.6e-6, 9.74e8, f"mu T {_ET} (aluminium on mild steel); e M {_SANDIA}; Ra S*; H M HB 99"),
    "copper": Surface(.53, .36, .55, .8e-6, 8.51e8, f"mu T {_ET}; e E from M {_SANDIA} (annealed 0.27); Ra S*; H M HB 87"),
    "brass": Surface(.51, .44, .65, .8e-6, 1.18e9, f"mu T {_ET}; e E (phosphor bronze M as proxy); Ra S*; H S/V* HV 120"),
    "lead": Surface(.95, .95, .15, 3.2e-6, 9.8e7, f"mu S {_RM} (row ambiguous: 0.95/0.95 or 0.5/0.3); e E; Ra E; H S* HB 10"),
    "tungsten": Surface(.50, .40, .85, .4e-6, 3.43e9, "mu E; e E; Ra E drawn wire; H S HV (low end)"),
    "zinc": Surface(.50, .45, None, 2.0e-6, 6.9e8, "mu S; e substrate; Ra E hot-dip; H E DPN 70"),
    "nickel": Surface(.40, .35, None, .8e-6, 5.4e9, "mu T Advanced Plating Tech EN properties (0.4 dry); e substrate; Ra E; H T HV 550"),
    "gold": Surface(.35, .30, None, .2e-6, 1.62e9, "mu E; e substrate; Ra E; H S* Knoop 165"),
    "tin": Surface(.40, .32, None, .8e-6, 7.8e7, "mu E / S* (0.32 on cast iron); e substrate; Ra E; H V* HV 8"),
    "anodic-oxide": Surface(.30, .30, None, .8e-6, 2.9e9, "mu S*; e substrate; Ra E Type II; H E HV 300"),
    "black-oxide": Surface(.60, .45, None, 1.6e-6, 1.37e9, "mu E; e substrate; Ra E (substrate's); H E (substrate's)"),
    "mirror-aluminium": Surface(.61, .47, None, 5e-9, 6e8, "mu E (as aluminium); e substrate (glass); Ra S* film; H S* film"),
    "chromium-film": Surface(.60, .45, None, 5e-9, 1.1e9, "mu E; e substrate (glass); Ra E as the aluminium mirror; H E bulk chromium HB 112"),
    # minerals, glass, ceramics, building
    "concrete": Surface(.57, .45, .60, 2e-6, 5e8, "mu T Rabbat & Russell 1985 / S RoyMech; e S (4.2 m/s); Ra S* trowelled; H S* cement paste HV"),
    "plaster": Surface(.50, .40, .30, 4e-6, 1.5e7, "mu E; e E; Ra E; H E (Knauf surface hardness >= 6e6, other indenter)"),
    "masonry": Surface(.60, .45, .55, 2e-5, 1e9, f"mu E (S {_ET} brick on masonry 0.6-0.7); e E; Ra E; H E"),
    "paver": Surface(.57, .45, .60, 1.5e-5, 6e8, "mu E (as concrete); e E; Ra E; H E"),
    "soda-lime-glass": Surface(.60, .45, .90, 3e-10, 5.9e9, f"mu S {_ET} glass on metal 0.5-0.7; e E (glass ball 0.86-0.93 M Sandeep et al.); Ra S* float AFM; H V* AGC Planibel HK 6 GPa"),
    "optical-glass": Surface(.60, .45, .90, 1e-9, 5.98e9, "mu E; e E; Ra E polished; H V Schott N-BK7 HK 610 (SF5 HK 410)"),
    "quartz": Surface(.60, .45, .93, 1e-9, 5.12e9, "mu E; e E; Ra E polished; H V* Corning HPFS 7980 HK 522"),
    # a natural rounded quartz sand grain's own surface (not a bridge material: the fountain's grains), its bulk the quartz substance's
    # (fused quartz: E 72 GPa and 2200 kg/m3, where crystalline quartz is about 95 GPa and 2650 kg/m3)
    "quartz-grain": Surface(.20, .18, .68, 2.3e-7, 6.0e9, "mu T Nardelli & Coop (Leighton Buzzard grain on grain, 0.18-0.22); e T Sandeep "
                            "et al. (grain on stainless, 1.7-2.4 m/s); Ra T Nardelli & Coop (Sq 0.29 um x 0.8); H T Nardelli & Coop "
                            "Table 3 Vickers", body="quartz"),
    "porcelain": Surface(.50, .40, .85, 3e-7, 5.5e9, "mu E; e E; Ra E glazed (S* 0.19-0.65 um polished); H E (HV 2.5-8 GPa S)"),
    "phosphor": Surface(.55, .45, .50, 2e-6, 2.2e9, "mu E; e E; Ra E (grains ~8 um S*); H S* bulk ZnS HK (upper bound: a porous layer is softer)"),
    "fr4": Surface(.35, .25, .60, 1e-6, 3.5e8, "mu E; e E; Ra E; H E (datasheet gives Rockwell M110 only)"),
    # woods, boards, papers, fabrics
    "pine": Surface(.50, .40, .55, 5e-6, 2.0e7, f"mu E / T {_WH} ch.4 p.4-19 (kinetic 0.3-0.5); e E; Ra S*; H T {_WH} Table 5-3a side hardness ~2000 N / 1e-4 m2"),
    "oak": Surface(.50, .40, .60, 4e-6, 6.0e7, f"mu S {_ET} (on cast iron) / T {_WH}; e E; Ra S*; H T {_WH} Table 5-3a white oak 6000 N"),
    "plywood": Surface(.45, .35, .60, 4e-6, 5.6e7, f"mu E; e E; Ra S*; H T {_WH} Table 5-3a yellow birch 5600 N"),
    "cork": Surface(.60, .50, .60, 2e-5, 1e6, "mu S* (0.4-1.2); e E; Ra E; H E"),
    "paper": Surface(.25, .20, .40, 3e-6, None, f"mu E / S {_ET} (on cast iron); e E thick card; Ra E"),
    "felt": Surface(.60, .50, .20, 5e-5, None, "mu V* synthetic felt; e E; Ra E"),
    "cotton": Surface(.35, .30, .20, 2e-5, None, "mu E / S*; e E (as felt); Ra E"),
    "carpet": Surface(.50, .40, .15, 1e-4, None, "mu E; e E; Ra E"),
    # polymers, rubber
    "pvc": Surface(.60, .50, .60, 8e-7, 9e6, "mu E; e E; Ra E; H E"),
    "pvc-rigid": Surface(.45, .40, .90, 8e-7, 1.2e8, f"mu E; e T Meyer et al. 2022 (30 mm steel sphere, 0.87-0.92); Ra E; H V {_AP}"),
    "nylon": Surface(.40, .30, .85, 1e-6, 1.8e8, f"mu S {_ET}; e E; Ra E; H V {_AP} dry (1.0e8 conditioned)"),
    "polypropylene": Surface(.30, .25, .80, 8e-7, 8e7, "mu E (Pouzada et al. 2006 S* 0.11/0.08, a Lube Magazine table 0.26 dynamic); e E; Ra E; H E"),
    "polyethylene": Surface(.20, .20, .80, 1e-6, 4.0e7, f"mu S {_ET}; e E; Ra E; H V {_AP}"),
    "abs": Surface(.35, .30, .75, 8e-7, 9.0e7, f"mu S* Pouzada et al. 2006; e E; Ra E; H V {_AP}"),
    "acrylic": Surface(.45, .40, .90, 5e-8, 1.75e8, f"mu S {_ET} (0.4-0.5); e E; Ra E cast sheet; H V* Evonik"),
    "polycarbonate": Surface(.38, .34, .90, 5e-8, 1.15e8, "mu S*; e E; Ra E; H V* Covestro"),
    "ptfe": Surface(.09, .07, .70, 1.5e-6, 2.5e7, f"mu V {_AP} (ASTM D1894 / D3702); e E; Ra E; H V {_AP} 2.3-2.7e7"),
    "polyimide": Surface(.40, .35, .85, 3e-8, 3e8, "mu E (DuPont film on film V* 0.63/0.48); e E bulk polyimide; Ra E; H E"),
    "elastomer": Surface(.90, .70, .70, 2e-6, 5e6, "mu E; e E from a vendor resilience range (e = sqrt(R)); Ra E; H E Gent, Shore A 60-70"),
    # paints and inks (coats)
    "alkyd-enamel": Surface(.35, .30, None, 5e-7, 1.5e8, "mu E; e substrate; Ra E; H E"),
    "latex-paint": Surface(.55, .45, None, 2e-6, 3e7, "mu E; e substrate; Ra E; H E"),
    "powder-coat": Surface(.35, .30, None, 2e-6, 1.8e8, "mu E; e substrate; Ra S* 1.5-3.5 um; H E"),
    "silkscreen": Surface(.40, .35, None, 2e-6, 1e8, "mu E; e substrate; Ra E; H E"),
}

# ---- ROLLING RESISTANCE FROM ROUGHNESS AND YIELD (the owner, 2026-12-31: "use material roughness and yeild"). The BREAKAWAY
# rolling resistance mu_r = M / (N R) of a hard sphere resting on the surface: the moment that tips it over a step of height h is
# N sqrt(2 R h - h^2) (rigid step, exact geometry), so mu_r = sqrt(2 R h - h^2) / R. The step is the surfaces' combined roughness
# sqrt(Ra1^2 + Ra2^2) (the composite RMS roughness, Hamrock; the equation catalogue's eq_WI5_3) plus the dimple the sphere has pressed
# into the softer body where the contact yields: when the Hertz peak pressure p0 = (6 N E*^2 / (pi^3 R^2))^(1/3) passes first yield,
# 1.6 Y (Johnson, Contact Mechanics, 1985), the contact is taken as fully plastic at the hardness H = 3 Y (Tabor), carrying N on the
# projected area 2 pi R d: the dimple is d = N / (2 pi R H). This is a breakaway (static) value, the hold a resting body has against
# rolling (the fountain's held turn holds up to it); it is not the steady loss of a rolling body (elastic hysteresis, about 1e-4 for
# steel on steel: Alaci et al. 2020, Materials 13, 5032), which this database does not model. Combining roughness and the plastic
# dimple as one step is this database's engineering choice, not a cited law (research: bulletin/material-contact-research-2026-12-31).
# Poisson's ratio is not in the substance records: E* takes 0.3 for both bodies (it moves E* by at most 9 %).
#
# A profile's ``rolling_resistance`` is the value at the REFERENCE CONTACT: a 10 mm radius steel BEARING BALL (the hard probe the
# friction values are measured against) resting under its own weight in standard gravity. ``rolling_breakaway`` gives the value
# for any pair, radius and load. The ball is the alloy steel's substance (E, density) with a bearing ball's finish and hardness.
REFERENCE_PROBE = "alloy-steel"
PROBE_SURFACE = Surface(.78, .42, .85, .025e-6, 6.9e9, "ISO 3290-1 grade G25 bearing ball: Ra 0.025 um (V, the standard's grade "
                        "table, as quoted by ball makers); 52100 steel HRC 60-66, about HV 700 (S)")
REFERENCE_RADIUS_M = .010
STANDARD_GRAVITY = 9.80665
POISSON = .3


def _surface_of(base: str, coat: str | None) -> Surface:
    if base == "probe":
        return PROBE_SURFACE
    return SURFACES[COATS[coat].substance if coat else base]


def _bulk(key: str) -> str:
    """The substance whose bulk (E, density) a surface key has."""
    if key == "probe":
        return REFERENCE_PROBE
    return SURFACES[key].body if key in SURFACES and SURFACES[key].body else key


def _bulk_hardness(base: str) -> float | None:
    """The hardness that yields under a sphere: the body's own (a thin coat is not what a dimple presses into)."""
    if base == "probe":
        return PROBE_SURFACE.hardness_pa
    return SURFACES[base].hardness_pa if base in SURFACES else None


def rolling_breakaway(a: tuple[str, str | None], b: tuple[str, str | None], radius_m: float, load_n: float) -> float:
    """Breakaway rolling resistance (M / (N R)) of a sphere of radius ``radius_m`` with surface ``a`` resting on surface ``b`` under
    ``load_n``; ``a`` and ``b`` are (substance, coat) as in PHYSICS, or ("probe", None) for the reference bearing ball."""
    from math import pi, sqrt
    sa, sb = _surface_of(*a), _surface_of(*b)
    step = sqrt(sa.roughness_ra_m ** 2 + sb.roughness_ra_m ** 2)
    ea, eb = (substance(_bulk(k)).youngs_pa for k in (a[0], b[0]))
    hardness = [h for h in (_bulk_hardness(a[0]), _bulk_hardness(b[0])) if h]
    if ea > 0 and eb > 0 and hardness:
        modulus = 1.0 / ((1 - POISSON ** 2) / ea + (1 - POISSON ** 2) / eb)
        peak = (6 * load_n * modulus ** 2 / (pi ** 3 * radius_m ** 2)) ** (1 / 3)
        soft = min(hardness)                          # the softer body yields (the bulk under a thin coat: its substance's)
        if peak > 1.6 * soft / 3.0:
            step += load_n / (2 * pi * radius_m * soft)
    step = min(step, radius_m)
    return sqrt(2 * radius_m * step - step * step) / radius_m


def reference_load_n() -> float:
    from math import pi
    return substance(REFERENCE_PROBE).density_kg_m3 * 4 / 3 * pi * REFERENCE_RADIUS_M ** 3 * STANDARD_GRAVITY


def _on_solid(base: str, coat: str | None) -> ContactProfile:
    """A hard body's contact on a solid surface: its friction and roughness are the surface's (the coat's, if coated), its bounce the
    body's (a coat's is its substrate's), its rolling resistance at the reference contact (``rolling_breakaway``)."""
    surface = _surface_of(base, coat)
    bounce = surface.restitution if surface.restitution is not None else SURFACES[base].restitution
    label = SUBSTANCES[base].label + (f" with {coat}" if coat else "")
    return ContactProfile(f"a hard body on {label}", surface.static_friction, surface.kinetic_friction, bounce,
                          rolling_breakaway(("probe", None), (base, coat), REFERENCE_RADIUS_M, reference_load_n()))


def _contact_key(base: str, coat: str | None) -> str:
    return f"{base}+{coat}" if coat else base


#: A bridge material carries the contact profile of the surface it shows: its PHYSICS (substance, coat), the same record that names
#: its look (studio_materials.BRIDGE "studio") and, for a lamp's emitter or envelope, the body its emission profile shines from. A
#: granular bed's profile is its own (light-table sand); a material without a solid surface record (water, the section plane, the
#: soils and turf, a living leaf, the LFP sleeve, the unresolved composite) has none.
CONTACT_PROFILES: dict[str, ContactProfile] = {
    "light-table-sand": _on_granular("silica-sand", .76, .54, .05, .10),
}
CONTACT_OF: dict[str, str] = {"light-table-sand": "light-table-sand"}


def contact(key: str) -> dict:
    """A contact profile's four numbers (CONTACT_FIELDS)."""
    c = CONTACT_PROFILES[key]
    return {"contact": key, "numbers": [float(getattr(c, k)) for k in CONTACT_FIELDS]}


def fluid(key: str) -> dict:
    """A fluid's ten numbers, its density, viscosity and surface tension from the fluids registry."""
    import fluids
    f, p = next(row for row in fluids.FLUIDS if row.key == key), FLUIDS[key]
    values = dict(density_kg_m3=f.density_kg_m3, viscosity_pa_s=f.viscosity_pa_s, surface_tension_n_m=f.surface_tension_n_m,
                  bulk_modulus_pa=p.bulk_modulus_pa, vapour_pressure_pa=p.vapour_pressure_pa, freezing_k=p.freezing_k,
                  boiling_k=p.boiling_k, specific_heat_j_kg_k=p.specific_heat_j_kg_k,
                  conductivity_w_m_k=p.conductivity_w_m_k, price_usd_l=p.price_usd_l)
    return {"fluid": key, "numbers": [float(values[k]) for k in FLUID_FIELDS]}


def granular(key: str) -> dict:
    g = AGGREGATES[key]
    return {"granular": key, "uscs": g.uscs, "numbers": [float(getattr(g, k)) for k in GRANULAR_FIELDS]}


def substance(key: str) -> Substance:
    """The substance with its structure and electrical values taken from milspec and em_materials where it names them."""
    s = SUBSTANCES[key]
    if s.milspec:
        import milspec
        m = milspec.MATERIAL_BY_KEY[s.milspec]
        s = replace(s, density_kg_m3=m.density_kg_m3, youngs_pa=m.youngs_pa, yield_pa=m.yield_pa,
                    ultimate_pa=m.ultimate_pa, elongation=m.elongation)
    if s.em:
        import em_materials
        e = em_materials.EM_MATERIALS[s.em]
        s = replace(s, electrical_s_m=e.conductivity_s_m, permittivity=e.relative_permittivity,
                    permeability=e.relative_permeability, loss_tangent=e.loss_tangent)
    return s


# the solid contact profiles (CONTACT_PROFILES, CONTACT_OF above), built once substance() exists
for _name, (_base, _coat) in PHYSICS.items():
    if _name in CONTACT_OF or _base not in SURFACES or (_coat and COATS[_coat].substance not in SURFACES):
        continue
    _key = _contact_key(_base, _coat)
    if _key not in CONTACT_PROFILES:
        CONTACT_PROFILES[_key] = _on_solid(_base, _coat)
    CONTACT_OF[_name] = _key
del _name, _base, _coat, _key


def bend_ductility(material: str) -> tuple[float, float]:
    """Nominal tensile fracture strain and its fractional stock variation."""
    from house_stock import METAL_ELONGATION_SPREAD

    return substance(PHYSICS[material][0]).elongation, METAL_ELONGATION_SPREAD


def bend_crack_probability(material: str, thickness_m: float, inside_radius_m: float) -> float:
    """Outer-fibre strain t/(2R+t) against the mill's uniform elongation spread.

    The nominal fracture radius is t/2*(1/elongation-1), from the
    engineering strain construction (MIT 2.810, 2015 homework 4(e)).
    This uses tensile elongation as a proxy for bend ductility; the stock
    certificate's existing spread supplies the stochastic transition.
    """
    from math import isfinite

    if not isfinite(thickness_m) or thickness_m <= 0 or not isfinite(inside_radius_m) or inside_radius_m < 0:
        raise ValueError("A bend needs positive sheet thickness and a nonnegative radius")
    elongation, spread = bend_ductility(material)
    strain = thickness_m / (2 * inside_radius_m + thickness_m)
    low, high = elongation * (1 - spread), elongation * (1 + spread)
    if high == low:
        return float(strain >= high)
    return max(0., min(1., (strain - low) / (high - low)))


def numbers(s: Substance, price: float | None = None) -> list[float]:
    return [float(getattr(s, f)) for f in PROFILE_FIELDS[:-1]] + [float(s.price if price is None else price)]


def profile(name: str) -> dict:
    """A bridge material's physics: its substance's sixteen numbers, its coat's (or None) and the coat's thickness."""
    if name not in PHYSICS:
        raise KeyError(f"material {name!r} has no physical profile in material_physics.PHYSICS")
    base, coat = PHYSICS[name]
    out = {"substance": base, "numbers": numbers(substance(base)), "coat": coat, "coat_numbers": None, "coat_m": 0.0}
    if coat:
        c = COATS[coat]
        out.update(coat_numbers=numbers(substance(c.substance), c.price_m2), coat_m=c.thickness_m)
    out["fluid"] = fluid(FLUID_OF[name]) if name in FLUID_OF else None
    out["granular"] = granular(GRANULAR_OF[name]) if name in GRANULAR_OF else None
    out["contact"] = contact(CONTACT_OF[name]) if name in CONTACT_OF else None
    out["surface"] = surface(name)
    return out


def surface(name: str) -> dict | None:
    """A bridge material's solid surface record (the coat's, if coated), with its sources; None without one."""
    base, coat = PHYSICS[name]
    key = COATS[coat].substance if coat else base
    if key not in SURFACES or name not in CONTACT_OF or CONTACT_OF[name] == name and name in GRANULAR_OF:
        return None
    s = SURFACES[key]
    return {"surface": key, "static_friction": s.static_friction, "kinetic_friction": s.kinetic_friction,
            "restitution": s.restitution, "roughness_ra_m": s.roughness_ra_m, "hardness_pa": s.hardness_pa, "source": s.source}


def check() -> None:
    import studio_materials
    missing = sorted(set(studio_materials.BRIDGE) - set(PHYSICS))
    extra = sorted(set(PHYSICS) - set(studio_materials.BRIDGE))
    if missing or extra:
        raise ValueError(f"material_physics: bridge materials without physics {missing}; physics without a bridge {extra}")
    for name in PHYSICS:
        profile(name)
    import fluids
    for key in FLUIDS:
        if key not in {row.key for row in fluids.FLUIDS}:
            raise ValueError(f"material_physics: fluid {key!r} is not in the fluids registry")
        fluid(key)
    for key in AGGREGATES:
        granular(key)
    for name, key in CONTACT_OF.items():
        if name not in PHYSICS or key not in CONTACT_PROFILES:
            raise ValueError(f"material_physics: contact {name!r} -> {key!r} names no material or profile")
    for key, s in SURFACES.items():
        if (s.body or key) not in SUBSTANCES or not (0. <= s.kinetic_friction <= s.static_friction) or s.roughness_ra_m <= 0. \
                or (s.restitution is not None and not 0. <= s.restitution <= 1.) or (s.hardness_pa is not None and s.hardness_pa <= 0.):
            raise ValueError(f"material_physics: surface {key!r} names no substance, is out of range or slides above its stick")
        if not s.source:
            raise ValueError(f"material_physics: surface {key!r} has no source")
    for key, c in CONTACT_PROFILES.items():
        values = [getattr(c, k) for k in CONTACT_FIELDS]
        if not all(0. <= v <= 1. for v in values) or c.kinetic_friction > c.static_friction:
            raise ValueError(f"material_physics: contact profile {key!r} is out of range or slides above its stick")
    for name, key in GRANULAR_OF.items():
        bed, body = AGGREGATES[key], SUBSTANCES[PHYSICS[name][0]]
        if PHYSICS[name][0] == key and body.density_kg_m3 != bed.dry_density_kg_m3:
            raise ValueError(f"material_physics: {name!r} has two dry densities")
