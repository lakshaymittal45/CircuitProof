"""IEC 60909 Three-Phase Short-Circuit & Breaker Duty Analysis via pandapower."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional
import pandapower as pp
import pandapower.shortcircuit as sc
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.pandapower_adapter import build_pandapower_net
from app.engineering.network_validation.validator import validate_network


class BusFaultResult(BaseModel):
    bus_id: str
    name: str
    vn_kv: float
    ikss_max_ka: Optional[float] = None
    ip_max_ka: Optional[float] = None
    ith_max_ka: Optional[float] = None
    skss_max_mva: Optional[float] = None
    ikss_min_ka: Optional[float] = None


class BreakerDutyCheck(BaseModel):
    breaker_id: str
    name: str
    bus_id: str
    breaking_capacity_ka: float
    bus_ikss_max_ka: Optional[float] = None
    margin_ka: Optional[float] = None
    duty_passed: Optional[bool] = None
    status: str  # "PASS" | "FAIL" | "UNKNOWN"
    reason: str


class ShortCircuitOutput(BaseModel):
    engine_name: str = "pandapower.shortcircuit"
    engine_version: str = pp.__version__
    standard_reference: str = "IEC 60909 (pandapower 3-phase implementation)"
    input_model_hash: str
    status: str  # "completed" | "insufficient_data" | "failed"
    execution_time_ms: float
    error_message: Optional[str] = None
    missing_inputs: List[str] = Field(default_factory=list)
    bus_faults: List[BusFaultResult] = Field(default_factory=list)
    breaker_checks: List[BreakerDutyCheck] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


def run_short_circuit(network: ElectricalNetwork) -> ShortCircuitOutput:
    """Execute IEC 60909 3-phase max/min fault calculations on supported models."""
    t0 = time.perf_counter()
    model_hash = network.compute_model_hash()

    validation = validate_network(network)
    if not validation.is_valid:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return ShortCircuitOutput(
            input_model_hash=model_hash,
            status="failed",
            execution_time_ms=round(elapsed, 3),
            error_message="; ".join(e.message for e in validation.errors),
        )

    # Check mandatory short-circuit source data (never silently invent!)
    missing: List[str] = []
    for gs in network.grid_sources:
        if gs.in_service and gs.s_sc_max_mva is None:
            missing.append(f"GridSource '{gs.id}' missing s_sc_max_mva")
    for gen in network.generators:
        if gen.in_service and gen.xd_ss_pu is None:
            missing.append(f"Generator '{gen.id}' missing xd_ss_pu")

    if missing:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return ShortCircuitOutput(
            input_model_hash=model_hash,
            status="insufficient_data",
            execution_time_ms=round(elapsed, 3),
            missing_inputs=missing,
            error_message="Short-circuit calculation cannot run without source fault parameters.",
            limitations=[
                "Requires s_sc_max_mva on all in-service grid sources and xd_ss_pu on in-service synchronous generators.",
            ],
        )

    mapping = build_pandapower_net(network)
    net = mapping.net
    assumptions = [
        *mapping.assumptions,
        "IEC 60909 c-factor applied per pandapower shortcircuit default (c_max=1.1 for >1kV, 1.05/1.10 LV).",
        "Three-phase symmetrical fault ('3ph') evaluated.",
    ]
    limitations = [
        "Initial release evaluates balanced 3-phase faults; single-line-to-ground faults require zero-sequence R0/X0 data.",
        "Does not imply full IEC 60909:2026 statutory compliance.",
    ]

    try:
        sc.calc_sc(net, fault="3ph", case="max", ip=True, ith=True)
    except Exception as exc:  # noqa: BLE001
        elapsed = (time.perf_counter() - t0) * 1000.0
        return ShortCircuitOutput(
            input_model_hash=model_hash,
            status="failed",
            execution_time_ms=round(elapsed, 3),
            error_message=f"Short-circuit max calculation failed: {exc}",
            assumptions=assumptions,
            limitations=limitations,
        )

    max_ikss: Dict[str, float] = {}
    max_ip: Dict[str, float] = {}
    max_ith: Dict[str, float] = {}
    max_skss: Dict[str, float] = {}

    for bus in network.buses:
        idx = mapping.bus_idx[bus.id]
        ikss = float(net.res_bus_sc.at[idx, "ikss_ka"])
        ip_val = float(net.res_bus_sc.at[idx, "ip_ka"]) if "ip_ka" in net.res_bus_sc.columns else float("nan")
        ith_val = float(net.res_bus_sc.at[idx, "ith_ka"]) if "ith_ka" in net.res_bus_sc.columns else float("nan")
        skss = float(net.res_bus_sc.at[idx, "skss_mw"]) if "skss_mw" in net.res_bus_sc.columns else (math.sqrt(3) * bus.voltage_level_kv * ikss)
        max_ikss[bus.id] = 0.0 if math.isnan(ikss) else round(ikss, 4)
        max_ip[bus.id] = None if math.isnan(ip_val) else round(ip_val, 4)
        max_ith[bus.id] = None if math.isnan(ith_val) else round(ith_val, 4)
        max_skss[bus.id] = 0.0 if math.isnan(skss) else round(skss, 4)

    # Optional minimum fault level if s_sc_min_mva provided on all grid sources
    min_ikss: Dict[str, Optional[float]] = {b.id: None for b in network.buses}
    has_all_min = all(gs.s_sc_min_mva is not None for gs in network.grid_sources if gs.in_service)
    if has_all_min and network.grid_sources:
        try:
            mapping_min = build_pandapower_net(network)
            sc.calc_sc(mapping_min.net, fault="3ph", case="min")
            for bus in network.buses:
                idx = mapping_min.bus_idx[bus.id]
                v = float(mapping_min.net.res_bus_sc.at[idx, "ikss_ka"])
                min_ikss[bus.id] = None if math.isnan(v) else round(v, 4)
        except Exception:  # noqa: BLE001
            assumptions.append("Minimum 3-phase fault calculation skipped due to incomplete min source parameters.")

    bus_faults = [
        BusFaultResult(
            bus_id=b.id,
            name=b.name,
            vn_kv=b.voltage_level_kv,
            ikss_max_ka=max_ikss[b.id],
            ip_max_ka=max_ip[b.id],
            ith_max_ka=max_ith[b.id],
            skss_max_mva=max_skss[b.id],
            ikss_min_ka=min_ikss[b.id],
        )
        for b in network.buses
    ]

    breaker_checks: List[BreakerDutyCheck] = []
    for cb in network.circuit_breakers:
        ik = max_ikss.get(cb.bus_id)
        if ik is None:
            breaker_checks.append(
                BreakerDutyCheck(
                    breaker_id=cb.id,
                    name=cb.name,
                    bus_id=cb.bus_id,
                    breaking_capacity_ka=cb.breaking_capacity_ka,
                    status="UNKNOWN",
                    reason=f"No fault current available for bus '{cb.bus_id}'.",
                )
            )
        else:
            passed = cb.breaking_capacity_ka >= ik
            breaker_checks.append(
                BreakerDutyCheck(
                    breaker_id=cb.id,
                    name=cb.name,
                    bus_id=cb.bus_id,
                    breaking_capacity_ka=cb.breaking_capacity_ka,
                    bus_ikss_max_ka=ik,
                    margin_ka=round(cb.breaking_capacity_ka - ik, 4),
                    duty_passed=passed,
                    status="PASS" if passed else "FAIL",
                    reason=(
                        f"Breaker Icu={cb.breaking_capacity_ka:.2f} kA >= Ik''={ik:.2f} kA."
                        if passed
                        else f"Breaker underrated: Icu={cb.breaking_capacity_ka:.2f} kA < Ik''={ik:.2f} kA."
                    ),
                )
            )

    elapsed = (time.perf_counter() - t0) * 1000.0
    return ShortCircuitOutput(
        input_model_hash=model_hash,
        status="completed",
        execution_time_ms=round(elapsed, 3),
        bus_faults=bus_faults,
        breaker_checks=breaker_checks,
        assumptions=assumptions,
        limitations=limitations,
    )
