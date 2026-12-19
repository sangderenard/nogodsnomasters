"""Wood as a material: its orthotropic elastic data and cutting calibration, and the house's pine stud.

The woodshop simulates with these; anything that only needs the material (the records cabinet's stock) takes it
from here without the simulation.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class OrthotropicWood:
    """Material data in the wood's local longitudinal/radial/tangential axes."""

    identity: str
    label: str
    moisture_content: float
    density_kg_m3: float
    youngs_l_pa: float
    youngs_r_pa: float
    youngs_t_pa: float
    shear_lr_pa: float
    shear_lt_pa: float
    shear_rt_pa: float
    poisson_lr: float
    poisson_lt: float
    poisson_rt: float
    cutting_energy_j_m3: float
    cutting_coefficient_pa: float
    edge_coefficient_n_m: float
    provenance: str

    def compliance_matrix(self) -> np.ndarray:
        """Symmetric 3-D engineering compliance in L/R/T order."""

        e_l, e_r, e_t = self.youngs_l_pa, self.youngs_r_pa, self.youngs_t_pa
        nu_rl = self.poisson_lr * e_r / e_l
        nu_tl = self.poisson_lt * e_t / e_l
        nu_tr = self.poisson_rt * e_t / e_r
        return np.asarray([
            [1 / e_l, -nu_rl / e_r, -nu_tl / e_t, 0, 0, 0],
            [-self.poisson_lr / e_l, 1 / e_r, -nu_tr / e_t, 0, 0, 0],
            [-self.poisson_lt / e_l, -self.poisson_rt / e_r, 1 / e_t, 0, 0, 0],
            [0, 0, 0, 1 / self.shear_rt_pa, 0, 0],
            [0, 0, 0, 0, 1 / self.shear_lt_pa, 0],
            [0, 0, 0, 0, 0, 1 / self.shear_lr_pa],
        ], dtype=float)


# A runnable first calibration, intentionally identified as such rather than
# presented as the design value for every species sold as "pine".  Elastic
# ratios follow the USDA Wood Handbook's orthotropic clear-wood convention;
# the cutting coefficients are the authored hand-saw calibration to replace
# when a selected stock/tool pair has measurements.
KILN_DRY_PINE_STUD = OrthotropicWood(
    identity="kiln-dry-pine-stud-v0",
    label="kiln-dried pine framing stud, 12% MC",
    moisture_content=0.12,
    density_kg_m3=450.0,
    youngs_l_pa=9.5e9,
    youngs_r_pa=0.78e9,
    youngs_t_pa=0.43e9,
    shear_lr_pa=0.72e9,
    shear_lt_pa=0.58e9,
    shear_rt_pa=0.075e9,
    poisson_lr=0.34,
    poisson_lt=0.36,
    poisson_rt=0.43,
    cutting_energy_j_m3=8.0e6,
    cutting_coefficient_pa=8.0e6,
    edge_coefficient_n_m=40.0,
    provenance=(
        "USDA Wood Handbook orthotropic form; initial authored pine/saw "
        "cutting calibration, not a structural design value"
    ),
)
