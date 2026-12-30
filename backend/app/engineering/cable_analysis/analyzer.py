"""Cable thermal analysis and power factor compensation (Qc = P*(tan phi1 - tan phi2))."""

from __future__ import annotations

import math
from typing import List, Optional
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.solver import BranchLoadingResult, LoadFlowOutput


class ReactiveCompensationResult(BaseModel):
    active_power_kw: float
    initial_power_factor: float
    target_power_factor: float
    required_qc_kvar: float
    formula_used: str = "Q_c = P * (tan(acos(PF_1)) - tan(acos(PF_2)))"
    assumptions: List[str] = Field(default_factory=list)


class CableAnalysisReport(BaseModel):
    branches: List[BranchLoadingResult] = Field(default_factory=list)
    overloaded_cable_ids: List[str] = Field(default_factory=list)
    missing_derating_cable_ids: List[str] = Field(default_factory=list)
    total_cable_losses_kw: float = 0.0
    compensation: Optional[ReactiveCompensationResult] = None


def calculate_capacitor_compensation(
    active_power_kw: float,
    initial_pf: float,
    target_pf: float,
) -> ReactiveCompensationResult:
    """Compute required capacitive reactive power Q_c = P * (tan(phi1) - tan(phi2))."""
    if not (0.1 <= initial_pf <= 1.0) or not (0.1 <= target_pf <= 1.0):
        raise ValueError("Power factors must be between 0.1 and 1.0.")
    if active_power_kw <= 0:
        raise ValueError("Active power must be positive.")

    if initial_pf >= target_pf:
        qc = 0.0
    else:
        phi1 = math.acos(initial_pf)
        phi2 = math.acos(target_pf)
        qc = active_power_kw * (math.tan(phi1) - math.tan(phi2))

    return ReactiveCompensationResult(
        active_power_kw=round(active_power_kw, 3),
        initial_power_factor=round(initial_pf, 4),
        target_power_factor=round(target_pf, 4),
        required_qc_kvar=round(max(0.0, qc), 3),
        assumptions=[
            "Assumes lagging inductive facility power factor and fundamental frequency (no harmonic resonance study).",
            "Resulting compensation must be validated via AC power flow.",
        ],
    )


def analyze_cables(
    network: ElectricalNetwork,
    lf: LoadFlowOutput,
    target_pf: float = 0.95,
) -> CableAnalysisReport:
    missing_derating = [
        c.id for c in network.cables if c.installation_method is None
    ]
    total_losses_kw = sum(b.pl_mw * 1000.0 for b in lf.branch_loadings)
    comp: Optional[ReactiveCompensationResult] = None
    if lf.converged and lf.power_balance and lf.power_balance.facility_power_factor is not None:
        p_kw = lf.power_balance.total_grid_import_mw * 1000.0
        if p_kw > 0 and lf.power_balance.total_grid_import_mvar > 0:
            comp = calculate_capacitor_compensation(
                active_power_kw=p_kw,
                initial_pf=min(1.0, max(0.1, lf.power_balance.facility_power_factor)),
                target_pf=target_pf,
            )

    return CableAnalysisReport(
        branches=lf.branch_loadings,
        overloaded_cable_ids=[b.branch_id for b in lf.branch_loadings if b.overloaded],
        missing_derating_cable_ids=missing_derating,
        total_cable_losses_kw=round(total_losses_kw, 4),
        compensation=comp,
    )
