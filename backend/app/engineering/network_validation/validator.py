"""Network topology and engineering consistency validator.

Validates the canonical ElectricalNetwork G = (V, E) before any simulation
or verification engine consumes it.
"""

from __future__ import annotations

from typing import List, Set
import networkx as nx
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork


class ValidationIssue(BaseModel):
    severity: str  # "error" | "warning"
    code: str
    component_id: str | None = None
    message: str


class NetworkValidationResult(BaseModel):
    is_valid: bool
    errors: List[ValidationIssue] = Field(default_factory=list)
    warnings: List[ValidationIssue] = Field(default_factory=list)
    connected_components_count: int = 0
    energized_bus_ids: List[str] = Field(default_factory=list)
    unenergized_load_ids: List[str] = Field(default_factory=list)


def validate_network(network: ElectricalNetwork, allow_disconnected: bool = False) -> NetworkValidationResult:
    """Perform full topological and electrical parameter validation on an ElectricalNetwork."""
    errors: List[ValidationIssue] = []
    warnings: List[ValidationIssue] = []

    bus_map = {b.id: b for b in network.buses}
    comp_map = network.component_map()

    if not network.buses:
        errors.append(ValidationIssue(
            severity="error",
            code="NO_BUSES",
            message="Network must contain at least one electrical bus.",
        ))
        return NetworkValidationResult(is_valid=False, errors=errors)

    # Check at least one slack / reference source
    active_sources = [g for g in network.grid_sources if g.in_service] + [
        gen for gen in network.generators if gen.in_service and gen.slack
    ]
    if not active_sources:
        errors.append(ValidationIssue(
            severity="error",
            code="NO_SLACK_SOURCE",
            message="Network must have at least one in-service GridSource or slack Generator.",
        ))

    # Validate bus references for attached equipment
    for gs in network.grid_sources:
        if gs.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=gs.id,
                message=f"GridSource '{gs.id}' references missing bus '{gs.bus_id}'.",
            ))
        elif abs(bus_map[gs.bus_id].voltage_level_kv - gs.voltage_level_kv) > 1e-3:
            errors.append(ValidationIssue(
                severity="error", code="VOLTAGE_MISMATCH", component_id=gs.id,
                message=f"GridSource '{gs.id}' voltage ({gs.voltage_level_kv} kV) does not match bus '{gs.bus_id}' ({bus_map[gs.bus_id].voltage_level_kv} kV).",
            ))

    for gen in network.generators:
        if gen.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=gen.id,
                message=f"Generator '{gen.id}' references missing bus '{gen.bus_id}'.",
            ))
        elif abs(bus_map[gen.bus_id].voltage_level_kv - gen.voltage_level_kv) > 1e-3:
            errors.append(ValidationIssue(
                severity="error", code="VOLTAGE_MISMATCH", component_id=gen.id,
                message=f"Generator '{gen.id}' voltage ({gen.voltage_level_kv} kV) does not match bus '{gen.bus_id}' ({bus_map[gen.bus_id].voltage_level_kv} kV).",
            ))

    for ld in network.loads:
        if ld.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=ld.id,
                message=f"Load '{ld.id}' references missing bus '{ld.bus_id}'.",
            ))
        elif abs(bus_map[ld.bus_id].voltage_level_kv - ld.voltage_level_kv) > 1e-3:
            errors.append(ValidationIssue(
                severity="error", code="VOLTAGE_MISMATCH", component_id=ld.id,
                message=f"Load '{ld.id}' voltage ({ld.voltage_level_kv} kV) does not match bus '{ld.bus_id}' ({bus_map[ld.bus_id].voltage_level_kv} kV).",
            ))

    for sg in network.static_generators:
        if sg.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=sg.id,
                message=f"StaticGenerator '{sg.id}' references missing bus '{sg.bus_id}'.",
            ))

    for bess in network.battery_storages:
        if bess.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=bess.id,
                message=f"BatteryStorage '{bess.id}' references missing bus '{bess.bus_id}'.",
            ))

    for cap in network.shunt_capacitors:
        if cap.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=cap.id,
                message=f"ShuntCapacitor '{cap.id}' references missing bus '{cap.bus_id}'.",
            ))

    # Exclude only the opened circuit, even when several share the same buses.
    terminals = {
        b.id: (b.from_bus_id, b.to_bus_id) for b in [*network.lines, *network.cables]
    }
    terminals.update({t.id: (t.hv_bus_id, t.lv_bus_id) for t in network.transformers})
    open_circuits: Set[str] = set()
    series_devices = [
        (sw, sw.element_id) for sw in network.switches if sw.element_type != "bus"
    ] + [(cb, cb.protected_element_id) for cb in network.circuit_breakers]
    for device, target_id in series_devices:
        if target_id not in comp_map or (
            target_id in terminals and device.bus_id not in terminals[target_id]
        ):
            errors.append(ValidationIssue(
                severity="error", code="INVALID_DEVICE_TERMINAL", component_id=device.id,
                message=f"{device.id} has no valid terminal on {target_id} at {device.bus_id}.",
            ))
        elif device.in_service and not device.closed:
            open_circuits.add(target_id)

    # Build bus-connectivity graph
    graph = nx.Graph()
    for b_id in bus_map:
        graph.add_node(b_id)

    # Validate transformers
    for tx in network.transformers:
        if tx.hv_bus_id not in bus_map or tx.lv_bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=tx.id,
                message=f"Transformer '{tx.id}' references missing HV/LV bus.",
            ))
            continue
        if tx.hv_bus_id == tx.lv_bus_id:
            errors.append(ValidationIssue(
                severity="error", code="SELF_LOOP_TRANSFORMER", component_id=tx.id,
                message=f"Transformer '{tx.id}' HV and LV buses cannot be identical.",
            ))
            continue
        hv_bus = bus_map[tx.hv_bus_id]
        lv_bus = bus_map[tx.lv_bus_id]
        if abs(hv_bus.voltage_level_kv - tx.vn_hv_kv) > 0.05 * tx.vn_hv_kv:
            errors.append(ValidationIssue(
                severity="error", code="TX_HV_VOLTAGE_MISMATCH", component_id=tx.id,
                message=f"Transformer '{tx.id}' HV rating ({tx.vn_hv_kv} kV) incompatible with bus '{hv_bus.id}' ({hv_bus.voltage_level_kv} kV).",
            ))
        if abs(lv_bus.voltage_level_kv - tx.vn_lv_kv) > 0.05 * tx.vn_lv_kv:
            errors.append(ValidationIssue(
                severity="error", code="TX_LV_VOLTAGE_MISMATCH", component_id=tx.id,
                message=f"Transformer '{tx.id}' LV rating ({tx.vn_lv_kv} kV) incompatible with bus '{lv_bus.id}' ({lv_bus.voltage_level_kv} kV).",
            ))
        if tx.vn_hv_kv <= tx.vn_lv_kv:
            errors.append(ValidationIssue(
                severity="error", code="TX_RATIO_INVALID", component_id=tx.id,
                message=f"Transformer '{tx.id}' vn_hv_kv ({tx.vn_hv_kv}) must exceed vn_lv_kv ({tx.vn_lv_kv}).",
            ))
        if tx.vkr_percent > tx.vk_percent:
            errors.append(ValidationIssue(
                severity="error", code="TX_IMPEDANCE_INVALID", component_id=tx.id,
                message=f"Transformer '{tx.id}' vkr_percent ({tx.vkr_percent}) cannot exceed vk_percent ({tx.vk_percent}).",
            ))
        if tx.in_service and tx.id not in open_circuits:
            graph.add_edge(tx.hv_bus_id, tx.lv_bus_id, component_id=tx.id)

    # Validate cables and lines
    for branch in [*network.cables, *network.lines]:
        if branch.from_bus_id not in bus_map or branch.to_bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=branch.id,
                message=f"Branch '{branch.id}' references missing bus.",
            ))
            continue
        if branch.from_bus_id == branch.to_bus_id:
            errors.append(ValidationIssue(
                severity="error", code="SELF_LOOP_BRANCH", component_id=branch.id,
                message=f"Branch '{branch.id}' cannot connect bus '{branch.from_bus_id}' to itself.",
            ))
            continue
        fb = bus_map[branch.from_bus_id]
        tb = bus_map[branch.to_bus_id]
        if abs(fb.voltage_level_kv - tb.voltage_level_kv) > 1e-3:
            errors.append(ValidationIssue(
                severity="error", code="BRANCH_VOLTAGE_MISMATCH", component_id=branch.id,
                message=f"Branch '{branch.id}' connects buses of different voltage levels ({fb.voltage_level_kv} kV vs {tb.voltage_level_kv} kV) without a transformer.",
            ))
        if branch.in_service and branch.id not in open_circuits:
            graph.add_edge(branch.from_bus_id, branch.to_bus_id, component_id=branch.id)

    # Validate switches (including bus-tie switches)
    for sw in network.switches:
        if sw.bus_id not in bus_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_BUS_REF", component_id=sw.id,
                message=f"Switch '{sw.id}' references missing bus '{sw.bus_id}'.",
            ))
            continue
        if sw.element_id not in comp_map:
            errors.append(ValidationIssue(
                severity="error", code="INVALID_ELEMENT_REF", component_id=sw.id,
                message=f"Switch '{sw.id}' references missing element '{sw.element_id}'.",
            ))
            continue
        if sw.element_type == "bus" and sw.closed and sw.in_service and sw.element_id in bus_map:
            fb = bus_map[sw.bus_id]
            tb = bus_map[sw.element_id]
            if abs(fb.voltage_level_kv - tb.voltage_level_kv) > 1e-3:
                errors.append(ValidationIssue(
                    severity="error", code="SWITCH_VOLTAGE_MISMATCH", component_id=sw.id,
                    message=f"Bus-tie switch '{sw.id}' connects incompatible bus voltages.",
                ))
            else:
                graph.add_edge(sw.bus_id, sw.element_id, component_id=sw.id)

    # Check energized paths from active sources
    source_buses: Set[str] = set()
    for gs in network.grid_sources:
        if gs.in_service and gs.bus_id in bus_map:
            source_buses.add(gs.bus_id)
    for gen in network.generators:
        if gen.in_service and gen.bus_id in bus_map:
            source_buses.add(gen.bus_id)

    energized_buses: Set[str] = set()
    for sb in source_buses:
        energized_buses.update(nx.node_connected_component(graph, sb))

    components_count = nx.number_connected_components(graph)
    if not allow_disconnected and len(energized_buses) < len(bus_map):
        isolated = sorted(set(bus_map.keys()) - energized_buses)
        errors.append(ValidationIssue(
            severity="error",
            code="DISCONNECTED_BUSES",
            message=f"Disconnected or unenergized buses detected: {isolated}.",
        ))

    unenergized_loads: List[str] = []
    for ld in network.loads:
        if ld.in_service and ld.bus_id in bus_map and ld.bus_id not in energized_buses:
            unenergized_loads.append(ld.id)
            errors.append(ValidationIssue(
                severity="error",
                code="UNENERGIZED_LOAD",
                component_id=ld.id,
                message=f"In-service load '{ld.id}' on bus '{ld.bus_id}' has no energized path from any active source.",
            ))

    # Parameter completeness warnings (short-circuit data)
    for gs in network.grid_sources:
        if gs.s_sc_max_mva is None:
            warnings.append(ValidationIssue(
                severity="warning",
                code="MISSING_GRID_SC_MVA",
                component_id=gs.id,
                message=f"GridSource '{gs.id}' lacks s_sc_max_mva; IEC 60909 short-circuit checks will return UNKNOWN.",
            ))

    return NetworkValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        connected_components_count=components_count,
        energized_bus_ids=sorted(energized_buses),
        unenergized_load_ids=sorted(unenergized_loads),
    )
