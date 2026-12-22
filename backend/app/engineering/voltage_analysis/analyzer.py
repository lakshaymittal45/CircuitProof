"""Voltage profile and drop analysis."""

from __future__ import annotations

from typing import List
from pydantic import BaseModel, Field

from app.engineering.load_flow.solver import LoadFlowOutput


class VoltageAnalysisReport(BaseModel):
    converged: bool
    min_bus_vm_pu: float
    max_bus_vm_pu: float
    max_voltage_deviation_percent: float
    max_feeder_drop_percent: float
    undervoltage_buses: List[str] = Field(default_factory=list)
    overvoltage_buses: List[str] = Field(default_factory=list)
    excessive_drop_branches: List[str] = Field(default_factory=list)
    overall_within_limits: bool


def analyze_voltage_profile(
    lf: LoadFlowOutput,
    max_allowed_drop_percent: float = 5.0,
) -> VoltageAnalysisReport:
    if not lf.converged or not lf.bus_voltages:
        return VoltageAnalysisReport(
            converged=False,
            min_bus_vm_pu=0.0,
            max_bus_vm_pu=0.0,
            max_voltage_deviation_percent=0.0,
            max_feeder_drop_percent=0.0,
            overall_within_limits=False,
        )

    vms = [b.vm_pu for b in lf.bus_voltages]
    under = [b.bus_id for b in lf.bus_voltages if b.violation_type == "undervoltage"]
    over = [b.bus_id for b in lf.bus_voltages if b.violation_type == "overvoltage"]
    max_dev = max(abs(v - 1.0) * 100.0 for v in vms)
    drops = [br.voltage_drop_percent for br in lf.branch_loadings]
    max_drop = max(drops) if drops else 0.0
    excess_drop = [
        f"{br.branch_id}: {br.voltage_drop_percent:.2f}% > {max_allowed_drop_percent:.2f}%"
        for br in lf.branch_loadings
        if br.voltage_drop_percent > max_allowed_drop_percent
    ]

    return VoltageAnalysisReport(
        converged=True,
        min_bus_vm_pu=min(vms),
        max_bus_vm_pu=max(vms),
        max_voltage_deviation_percent=round(max_dev, 3),
        max_feeder_drop_percent=round(max_drop, 3),
        undervoltage_buses=under,
        overvoltage_buses=over,
        excessive_drop_branches=excess_drop,
        overall_within_limits=(not under and not over and not excess_drop),
    )
