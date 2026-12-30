"""Deterministic N-1 Contingency Analysis Engine."""

from __future__ import annotations

from copy import deepcopy
from typing import List, Optional
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.solver import run_load_flow
from app.engineering.network_validation.validator import validate_network


class ContingencyEventResult(BaseModel):
    scenario_name: str
    outage_element_type: str  # "transformer" | "cable" | "grid_source"
    outage_element_id: str
    mitigation_applied: Optional[str] = None
    converged: bool
    survived_critical_loads: bool
    survived_all_loads: bool
    disconnected_loads: List[str] = Field(default_factory=list)
    overloaded_elements: List[str] = Field(default_factory=list)
    voltage_violations: List[str] = Field(default_factory=list)
    status: str  # "PASS" | "FAIL" | "UNKNOWN"
    explanation: str


class ContingencyAnalysisReport(BaseModel):
    input_model_hash: str
    total_events: int
    passed_events: int
    failed_events: int
    n_minus_1_passed: bool
    events: List[ContingencyEventResult] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


def _evaluate_outage(
    base_network: ElectricalNetwork,
    outage_type: str,
    element_id: str,
    scenario_name: str,
) -> ContingencyEventResult:
    mod = deepcopy(base_network)
    mitigation: Optional[str] = None

    if outage_type == "transformer":
        for tx in mod.transformers:
            if tx.id == element_id:
                tx.in_service = False
    elif outage_type == "cable":
        for c in mod.cables:
            if c.id == element_id:
                if c.parallel_runs > 1:
                    c.parallel_runs -= 1
                    mitigation = f"Single parallel conductor lost on {c.id}; remaining {c.parallel_runs} run(s) carry load."
                else:
                    c.in_service = False
    elif outage_type == "grid_source":
        for gs in mod.grid_sources:
            if gs.id == element_id:
                gs.in_service = False
        # If all grid sources are out, open MV-LV incomers (anti-islanding) and dispatch backup generator
        if not any(g.in_service for g in mod.grid_sources) and mod.generators:
            for tx in mod.transformers:
                tx.in_service = False
            backup = mod.generators[0]
            backup.in_service = True
            backup.slack = True
            # Shed non-critical loads if generator capacity < total demand
            total_crit_mw = sum(load.p_mw * load.demand_factor for load in mod.loads if load.in_service and load.is_critical)
            total_all_mw = sum(load.p_mw * load.demand_factor for load in mod.loads if load.in_service)
            if backup.sn_mva * backup.cos_phi * 0.95 < total_all_mw:
                for load in mod.loads:
                    if not load.is_critical:
                        load.in_service = False
                mitigation = (
                    f"Opened utility incomer & activated backup generator '{backup.id}' as island slack; "
                    f"shed non-critical loads (critical demand={total_crit_mw:.3f} MW)."
                )
            else:
                mitigation = f"Opened utility incomer & activated backup generator '{backup.id}' as island slack."

    # Check energized paths allowing disconnected buses so we can identify exact dropped loads
    val = validate_network(mod, allow_disconnected=True)
    energized = set(val.energized_bus_ids)
    disconnected_loads = [
        ld.id for ld in base_network.loads
        if ld.in_service and (
            ld.bus_id not in energized
            or next((not mld.in_service for mld in mod.loads if mld.id == ld.id), False)
        )
    ]
    disconnected_critical = [
        ld.id for ld in base_network.loads
        if ld.in_service and ld.is_critical and ld.id in disconnected_loads
    ]

    if disconnected_critical or not val.energized_bus_ids:
        return ContingencyEventResult(
            scenario_name=scenario_name,
            outage_element_type=outage_type,
            outage_element_id=element_id,
            mitigation_applied=mitigation,
            converged=False,
            survived_critical_loads=False,
            survived_all_loads=False,
            disconnected_loads=disconnected_loads,
            status="FAIL",
            explanation=(
                f"Outage of {outage_type} '{element_id}' de-energizes critical load(s): {disconnected_critical}."
            ),
        )

    # Prune de-energized elements from temp model before running pandapower on energized island
    sub = deepcopy(mod)
    sub.buses = [b for b in mod.buses if b.id in energized]
    sub.grid_sources = [g for g in mod.grid_sources if g.in_service and g.bus_id in energized]
    sub.generators = [g for g in mod.generators if g.in_service and g.bus_id in energized]
    sub.transformers = [t for t in mod.transformers if t.in_service and t.hv_bus_id in energized and t.lv_bus_id in energized]
    sub.cables = [c for c in mod.cables if c.in_service and c.from_bus_id in energized and c.to_bus_id in energized]
    sub.lines = [line for line in mod.lines if line.in_service and line.from_bus_id in energized and line.to_bus_id in energized]
    sub.loads = [load for load in mod.loads if load.in_service and load.bus_id in energized]
    sub.static_generators = [s for s in mod.static_generators if s.in_service and s.bus_id in energized]
    sub.battery_storages = [b for b in mod.battery_storages if b.in_service and b.bus_id in energized]
    sub.shunt_capacitors = [sc for sc in mod.shunt_capacitors if sc.in_service and sc.bus_id in energized]
    # Keep only devices attached to equipment retained in the island.
    retained = sub.component_map()
    sub.circuit_breakers = [
        cb for cb in mod.circuit_breakers
        if cb.bus_id in energized and cb.protected_element_id in retained
    ]
    breaker_ids = {cb.id for cb in sub.circuit_breakers}
    sub.protection_relays = [r for r in mod.protection_relays if r.breaker_id in breaker_ids]
    sub.switches = [
        sw for sw in mod.switches
        if sw.bus_id in energized and (
            (sw.element_type == "bus" and sw.element_id in energized)
            or (sw.element_type != "bus" and sw.element_id in retained)
        )
    ]

    # During N-1 emergency contingency, allow up to 100% emergency thermal rating on surviving elements
    for tx in sub.transformers:
        tx.max_loading_percent = max(tx.max_loading_percent, 100.0)
    for c in sub.cables:
        c.max_loading_percent = max(c.max_loading_percent, 100.0)

    lf = run_load_flow(sub)
    if not lf.converged:
        return ContingencyEventResult(
            scenario_name=scenario_name,
            outage_element_type=outage_type,
            outage_element_id=element_id,
            mitigation_applied=mitigation,
            converged=False,
            survived_critical_loads=False,
            survived_all_loads=False,
            disconnected_loads=disconnected_loads,
            status="FAIL",
            explanation=f"Post-contingency AC power flow did not converge: {lf.error_message}",
        )

    overloads = [*lf.overloaded_transformers, *lf.overloaded_branches]
    v_viols = lf.voltage_violations
    passed = (len(disconnected_critical) == 0) and (len(overloads) == 0) and (len(v_viols) == 0)

    return ContingencyEventResult(
        scenario_name=scenario_name,
        outage_element_type=outage_type,
        outage_element_id=element_id,
        mitigation_applied=mitigation,
        converged=True,
        survived_critical_loads=len(disconnected_critical) == 0,
        survived_all_loads=len(disconnected_loads) == 0,
        disconnected_loads=disconnected_loads,
        overloaded_elements=overloads,
        voltage_violations=v_viols,
        status="PASS" if passed else "FAIL",
        explanation=(
            "N-1 contingency survived with all critical loads energized and zero thermal/voltage violations."
            if passed
            else f"Contingency violations: disconnected={disconnected_loads}, overloads={overloads}, voltages={v_viols}."
        ),
    )


def run_n_minus_1_contingency(network: ElectricalNetwork) -> ContingencyAnalysisReport:
    """Run deterministic N-1 contingency checks across transformers and utility sources."""
    events: List[ContingencyEventResult] = []

    for tx in network.transformers:
        if tx.in_service:
            events.append(_evaluate_outage(network, "transformer", tx.id, f"N-1 Outage: {tx.id}"))

    for gs in network.grid_sources:
        if gs.in_service:
            events.append(_evaluate_outage(network, "grid_source", gs.id, f"N-1 Outage: {gs.id}"))

    for cable in network.cables:
        if cable.in_service:
            events.append(_evaluate_outage(network, "cable", cable.id, f"N-1 Outage: {cable.id}"))

    passed = sum(1 for e in events if e.status == "PASS")
    failed = sum(1 for e in events if e.status == "FAIL")

    return ContingencyAnalysisReport(
        input_model_hash=network.compute_model_hash(),
        total_events=len(events),
        passed_events=passed,
        failed_events=failed,
        n_minus_1_passed=(failed == 0 and len(events) > 0),
        events=events,
        limitations=[
            "Deterministic N-1 static contingency evaluation only; does not compute probabilistic SAIDI/SAIFI or transient transfer switching dynamics.",
        ],
    )
