"""How a plant grows and takes damage: one law, one lane per segment.

A plant is a tree of segments. Each has a stem and a leaf (shares of the full-grown size, 0 to 1), harm (0 whole, 1 severed)
and sap (0 dry, 1 full), and knows its parent's. The plant as a whole has a store of what its leaves made and its stems and
leaves are built from. A plant table (plant_objects.py) holds many plants' segments as the lanes of its object: its first row
gathers the parents' values and the weather, this law advances every lane, its last row adds up the store and poses the bodies.

    growth   a segment starts once its parent has grown, so a vine lengthens at its tips; its leaf follows its stem
    sap      follows the parent's, segment by segment, and a severed or withered stem carries none
    withering a segment without sap shrinks away; what grows back starts again from the living parent
    damage   ``bite`` is the share of the leaf eaten in this step, ``cut`` the harm done to the stem in it
    healing  closes a wound with what the store can spend; a severed stem dies back, and a new one grows from the living parent

``dt`` is in days of growth. The store is counted in full-grown segments: a stem costs STEM_COST of one, a leaf LEAF_COST.
"""
import sympy as sp

NAME = "plant_segment"
LANES = 16                      # the compiled batch; a table's lanes are padded to a whole number of them
SHARED = ("dt", "light", "warmth")
LANE = ("stem", "leaf", "harm", "sap", "parent_stem", "parent_sap", "store", "bite", "cut", "vigor")
OUTPUTS = ("stem_next", "leaf_next", "harm_next", "sap_next", "income")

STEM_RATE = .30                 # of its length a day, at its best
LEAF_RATE = .45                 # a day
WITHER_RATE = .60               # a day, bone dry
SAP_RATE = 6.                   # a day for each segment
HEAL_RATE = .20                 # a day
SEVERED, SEVERED_EDGE = .70, .04
STUB = .012                     # of a stem: less than a few of these is gone
LIGHT_HALF, STORE_HALF = .25, .20
MADE = .16                      # what one full leaf makes a day in full light, in segments
BREATHED = .012                 # what a full segment uses a day
STEM_COST, LEAF_COST = .35, .65


def equations():
    s = {name: sp.Symbol(name, real=True) for name in SHARED + LANE}
    dt, stem, leaf, harm, sap = (s[k] for k in ("dt", "stem", "leaf", "harm", "sap"))
    gone = lambda rate: 1 - sp.exp(-rate * dt)
    working = s["vigor"] * s["warmth"] * sap
    building = working * s["store"] / (s["store"] + STORE_HALF)
    reached = sp.Min(1, sp.Max(0, 10 * s["parent_stem"] - 9))
    withered = gone(WITHER_RATE * sp.Max(0, 1 - 2 * sap))
    stem_next = sp.Min(1, stem + dt * STEM_RATE * building * reached) * (1 - withered)
    leaf_next = (leaf + gone(LEAF_RATE * building * sp.Max(0, 2 * stem - 1)) * (1 - leaf)) * (1 - s["bite"]) * (1 - withered)
    carries = 1 / (1 + sp.exp((harm - SEVERED) / SEVERED_EDGE))
    # A wound heals while sap still passes it; a severed stem does not knit, its harm goes when it has withered away.
    harm_next = sp.Min(1, harm + s["cut"]) * sp.exp(-HEAL_RATE * dt * s["parent_sap"] * s["store"] * carries) * (1 - sp.exp(-stem / STUB))
    sap_next = sap + gone(SAP_RATE) * (s["parent_sap"] * sp.Min(1, 10 * s["parent_stem"]) * carries - sap)
    made = MADE * leaf * working * s["light"] / (s["light"] + LIGHT_HALF)
    built = STEM_COST * sp.Max(0, stem_next - stem) + LEAF_COST * sp.Max(0, leaf_next - leaf)
    income = dt * (made - BREATHED * (stem + leaf)) - built
    return tuple(sp.Eq(sp.Symbol(name), value) for name, value in
                 zip(OUTPUTS, (stem_next, leaf_next, harm_next, sap_next, income), strict=True))


def compile_law(directory):
    """The law as a Nodus law row's library (Turing), with plant-law-product.json beside it."""
    import json
    from pathlib import Path

    from light_thermal import _compile

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    product = _compile(equations(), NAME, directory, batch=LANES)
    if set(product.input_names) != set(SHARED + LANE) or set(product.output_names) != set(OUTPUTS):
        raise RuntimeError(f"The plant law's columns changed: {product.input_names} -> {product.output_names}")
    (directory / "plant-law-product.json").write_text(json.dumps({
        "library": product.library_path.name, "entry": product.name, "lanes": LANES,
        "inputs": product.input_names, "outputs": product.output_names}, indent=2), encoding="utf-8")
    return product


if __name__ == "__main__":
    import sys

    print(compile_law(sys.argv[1]))
