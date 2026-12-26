# Soil as a continuous material: the short design (2026-12-25)

**Built since this was written (2026-12-25, evening); see the soil packing section of `next-lay-house-pieces-2026-12-24.md`.** The owner said yes to all three
questions below. Two things differ from this page: the three laws are one product (`soil_press`, 20 inputs, 7 outputs, 64 cells a call), and loose fill packs
by Hough's index at its loose void ratio, from its own weight on (last section; the first version had a straight line without a source).
Law: `engine_toy/excavation_water.py` (`wall_press`, `wheel_press`, `soil_packing`, `packing_settings`).
Test: `engine_toy/tests/test_soil_packing.py`.

## The number
**Packing** is how much solid soil stands in a space, compared with the same soil lying undisturbed (1). Loose fill is below 1, pressed soil above.
It takes the place of the cell's `height` in the saved ground, because height = mass / packing. A cell keeps nine values, not ten.

## The rule
1. A wall takes room from the first cell. Empty room in the cell is used first.
2. The cell packs only as far as it must, and no further than the pressure can pack it.
3. Soil that still has no room goes to the next cell, with its water. That repeats to the edge of the earth wedge above the wall's foot.
4. What is left after that is pushed out at the surface.
Under a wheel the same law runs with the wheel's pressure, and the cell packs to what that pressure gives. Footsteps are left out.
Solid and water are conserved, and packing never falls by itself. Digging and refilling is what loosens soil.

## Where the numbers come from
| Number | Source |
|---|---|
| Natural density, pores, friction, cohesion | Our own soil table, `material_physics.AGGREGATES` |
| How fast pressure packs | Hough 1957, Cc = 0.30 (e0 - 0.27), read in search listings, not in the original. For fine soils: **sand has no source of its own** |
| Pressure the soil has already carried | Fitted to measured topsoil cores, Schjonning 2023 eq. 6 (https://doi.org/10.1016/j.still.2022.105589), at 120 kPa. Clay is outside the tested range |
| Densest state | Standard Proctor, UFC 3-220-01N table 8-3.1 (https://buildingcriteria1.tpub.com/ufc_3_220_01n/ufc_3_220_01n0084.htm) |
| Strongest push before soil rises | Rankine-Bell passive pressure (https://en.wikipedia.org/wiki/Lateral_earth_pressure), and its 45 - phi/2 wedge |
| Wheel pressure at depth | Boussinesq, middle of a round patch |
Check: at 60 and 180 kPa the topsoil line is within 1.5 and 2.5 points of the measured strain. It is fitted at 120.

## What it gives: share of the wall's movement that is packed, the rest is pushed out (2.4 m of soil against the wall)
| Soil | Moves 0.1 m | 0.3 m | 0.6 m |
|---|---|---|---|
| Topsoil, undisturbed | 9 % | 2 % | 1 % |
| Clay-loam subsoil, undisturbed | 9 % | 2 % | 1 % |
| Clay, undisturbed | 31 % | 9 % | 3 % |
| Any of the four soils, as loose fill (packing 0.85) | 82-84 % (sand 70 %) | 51-57 % (sand 26 %) | 26-34 % (sand 11 %) |
So undisturbed ground mostly rises, as real ground does. Loose fill, such as the backfill beside a basement wall, takes most of a small move.
A car on an undisturbed lawn leaves no mark at 0.6 m cells. On loose fill it sinks about 10 cm.

## Questions for the owner
1. **What lies below 0.6 m?** The lot is declared topsoil over **stone**, and stone does not pack, so a basement wall would push nearly everything out.
   Recommended: put the clay-loam subsoil we already have between them, with stone further down.
2. **Is the soil right beside the basement walls loose backfill?** Recommended: yes, one cell wide at packing 0.85, as at a real house. It gives walls room.
3. **Should soil that falls land loose?** Today `wet_collapse` lands it 1.22 times *denser* than undisturbed ground (packing number 0.18, up to 0.32 when wet).
   With this number that is backwards for dry soil. Recommended: land at 1 / (1 + swell), using the swells in `house_excavation` (clay 0.24, loam 0.17, sand 0.09).

## The row change, after a yes (not built)
- `pond_ground` settings version 3: per material the seven soil numbers. Version 1 and 2 still load; an old cell's packing is mass / height, an empty cell's is 1.
  The saved blob needs its own version step, because the ninth-value layout keeps its width but the second value changes meaning.
- A cell may hold mass above 1. Every "full" test in the row (`mass >= 1`) becomes a test of height; the turf, load, pore and geometry code read height from the new number.
  Pores come from the cell's own packing instead of one lot-wide 0.46.
- Digging gives the cell's mass to the spoil, so a dense cell gives more. Filling puts soil in at the loose packing, so a refilled hole mounds or leaves spoil over.
- The three laws run as law rows in the same loop as the existing three. The main session compiles them; no compile has been tried.
- A new order on the ground's order wire: a wall's old and new plane, its width, foot and grade. A second for a wheel: place, pressure, patch radius.
- **Nothing in the laid house sends either order yet.** The wall press and the Room Edit card worked in the old shell and have no Nodus row, and no vehicle's wheels
  are on a wire. Walls need the Room Edit card laid first.
- The dig banks stay as they are, and the ground is not carved through them, until this works and the owner has seen it.

## The line without a source: what measurement says (2026-12-25, night)
**The assumption is wrong in one direction: it packs loose fill too easily between its own weight and about 100 kPa.**
Best open measurement: Tang, Cui, Eslami, Defossez 2009, Geoderma 148, 282-290 (https://arxiv.org/abs/0812.4938). Topsoil sieved at 2 mm, put loose in the cell,
pressed at 15, 30, 50, 100 ... 800 kPa. Their soil C (34 % clay, 51 % silt) is the nearest to our clay loam. Values read by eye off figure 3, about +-0.02.

| Test (start void ratio, water) | 30 kPa | 50 kPa | 100 kPa |
|---|---|---|---|
| **T25 (0.98, 21.9 %)**, our fill starts at 0.95: measured | 0.93 | 0.88 | 0.77 |
| our straight line, started at the same place | 0.85 | 0.75 | 0.65 |
| Hough's 0.30 (e - 0.27), with e the loose void ratio | 0.92 | 0.87 | 0.80 |
| T24 (1.06, 16.8 %), drier: measured | 1.05 | 1.03 | 0.99 |
| our line / Hough | 0.89 / 0.99 | 0.77 / 0.94 | 0.65 / 0.86 |

- **Replaced (now in `soil_packing`):** Hough's index taken at the *loose* void ratio, falling from the soil's own weight, for soil packed below 1. It is within 0.04 of T25,
  which is now a test. Damp soil starting looser packs more than it says (T19: 0.81 against 1.00 at 100 kPa); dry soil packs less. Water is not in the packing law at all.
- **Known flaw:** one packing number cannot tell fill packed past its natural density from old ground. There a second press packs up to .02 more, a third nothing.
- Other relations, not usable as they stand: Larson, Gupta, Useche 1980 (https://doi.org/10.2136/sssaj1980.03615995004400030002x), density straight on log pressure,
  but only from about 98 kPa up. Bailey, Johnson, Schafer 1986 (https://www.sciencedirect.com/science/article/abs/pii/S0021863486800403) runs from zero pressure and
  would fit best; its coefficients are behind a paywall.
- The law keeps its 20 inputs, 7 outputs and their order. Nothing has been compiled, so one compile still covers it.
