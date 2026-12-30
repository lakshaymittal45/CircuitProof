"""Protection Coordination Analysis (IEC 60255 / IEEE C37.112 IDMT Curves)."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork, ProtectionRelay
from app.engineering.short_circuit.calculator import ShortCircuitOutput


# (k, alpha) for standard IDMT inverse-time curves
IDMT_CONSTANTS: Dict[str, Tuple[float, float]] = {
    "IEC_SI": (0.14, 0.02),
    "IEC_VI": (13.5, 1.0),
    "IEC_EI": (80.0, 2.0),
    "IEEE_MI": (0.0515, 0.02),
    "IEEE_VI": (19.61, 2.0),
    "IEEE_EI": (28.2, 2.0),
}


def compute_idmt_trip_time_s(
    fault_current_a: float,
    pickup_current_a: float,
    tms: float,
    curve_type: str = "IEC_SI",
) -> Optional[float]:
    """Compute IDMT operating time in seconds. Returns None if fault < pickup."""
    if pickup_current_a <= 0 or fault_current_a <= pickup_current_a:
        return None
    k, alpha = IDMT_CONSTANTS.get(curve_type, (0.14, 0.02))
    psm = fault_current_a / pickup_current_a
    denom = (psm ** alpha) - 1.0
    if denom <= 1e-9:
        return None
    return round(tms * (k / denom), 4)


class RelayCoordinationPairResult(BaseModel):
    primary_relay_id: str
    backup_relay_id: str
    fault_bus_id: str
    fault_current_ka: Optional[float] = None
    primary_trip_s: Optional[float] = None
    backup_trip_s: Optional[float] = None
    cti_actual_s: Optional[float] = None
    cti_required_s: float
    status: str  # "PASS" | "FAIL" | "UNKNOWN"
    reason: str
    trip_curve: List[Dict[str, Optional[float]]] = Field(default_factory=list)


class ProtectionCoordinationReport(BaseModel):
    input_model_hash: str = ""
    standard_reference: str = "IEC 60255 / IEEE C37.112 IDMT"
    cti_required_s: float
    relay_pairs: List[RelayCoordinationPairResult] = Field(default_factory=list)
    overall_status: str  # "PASS" | "FAIL" | "UNKNOWN" | "NOT_APPLICABLE"
    assumptions: List[str] = Field(default_factory=list)


def _find_relay_bus(relay: ProtectionRelay, network: ElectricalNetwork) -> Optional[str]:
    for cb in network.circuit_breakers:
        if cb.id == relay.breaker_id:
            return cb.bus_id
    return None


def analyze_protection_coordination(
    network: ElectricalNetwork,
    sc_output: Optional[ShortCircuitOutput],
    cti_required_s: float = 0.30,
) -> ProtectionCoordinationReport:
    """Evaluate primary-backup IDMT time coordination using computed fault currents."""
    if not network.protection_relays:
        return ProtectionCoordinationReport(
            input_model_hash=network.compute_model_hash(),
            cti_required_s=cti_required_s,
            overall_status="NOT_APPLICABLE",
            assumptions=["No protection relays defined in canonical network."],
        )

    if sc_output is None or sc_output.status != "completed":
        return ProtectionCoordinationReport(
            input_model_hash=network.compute_model_hash(),
            cti_required_s=cti_required_s,
            overall_status="UNKNOWN",
            assumptions=["Short-circuit fault currents unavailable; relay trip times cannot be evaluated."],
        )

    fault_map_ka = {bf.bus_id: bf.ikss_max_ka for bf in sc_output.bus_faults}
    relay_map = {r.id: r for r in network.protection_relays}
    tx_map = {t.id: t for t in network.transformers}
    cable_map = {c.id: c for c in network.cables}

    pair_results: List[RelayCoordinationPairResult] = []
    any_fail = False
    any_unknown = False

    for relay in network.protection_relays:
        if not relay.upstream_relay_id or relay.upstream_relay_id not in relay_map:
            continue
        backup = relay_map[relay.upstream_relay_id]
        primary_bus = _find_relay_bus(relay, network)
        if not primary_bus:
            any_unknown = True
            pair_results.append(RelayCoordinationPairResult(
                primary_relay_id=relay.id,
                backup_relay_id=backup.id,
                fault_bus_id="UNKNOWN",
                cti_required_s=cti_required_s,
                status="UNKNOWN",
                reason=f"Cannot locate breaker bus for relay '{relay.id}'.",
            ))
            continue

        # Determine fault bus at downstream end of protected element
        fault_bus = primary_bus
        if relay.protected_element_id in cable_map:
            fault_bus = cable_map[relay.protected_element_id].to_bus_id
        elif relay.protected_element_id in tx_map:
            fault_bus = tx_map[relay.protected_element_id].lv_bus_id

        ik_ka = fault_map_ka.get(fault_bus)
        if ik_ka is None or ik_ka <= 0:
            any_unknown = True
            pair_results.append(RelayCoordinationPairResult(
                primary_relay_id=relay.id,
                backup_relay_id=backup.id,
                fault_bus_id=fault_bus,
                cti_required_s=cti_required_s,
                status="UNKNOWN",
                reason=f"Missing fault current at bus '{fault_bus}'.",
            ))
            continue

        # Scale fault current to relay's own voltage level if upstream relay is on HV side of transformer
        backup_bus = _find_relay_bus(backup, network)
        v_fault_kv = next((b.voltage_level_kv for b in network.buses if b.id == fault_bus), relay.voltage_level_kv)
        i_fault_primary_a = ik_ka * 1000.0 * (v_fault_kv / relay.voltage_level_kv)
        i_fault_backup_a = ik_ka * 1000.0 * (v_fault_kv / backup.voltage_level_kv)

        t_prim = compute_idmt_trip_time_s(i_fault_primary_a, relay.pickup_current_a, relay.tms, relay.curve_type)
        t_back = compute_idmt_trip_time_s(i_fault_backup_a, backup.pickup_current_a, backup.tms, backup.curve_type)

        # Refer both curves to the same fault bus for a common current axis.
        curve = [
            dict(ka=round(ik_ka * i / 20, 4),
                 primary=compute_idmt_trip_time_s(i_fault_primary_a * i / 20, relay.pickup_current_a, relay.tms, relay.curve_type),
                 backup=compute_idmt_trip_time_s(i_fault_backup_a * i / 20, backup.pickup_current_a, backup.tms, backup.curve_type))
            for i in range(1, 21)
        ]
        if t_prim is None or t_back is None:
            any_fail = True
            pair_results.append(RelayCoordinationPairResult(
                primary_relay_id=relay.id,
                backup_relay_id=backup.id,
                fault_bus_id=fault_bus,
                fault_current_ka=ik_ka,
                primary_trip_s=t_prim, trip_curve=curve,
                backup_trip_s=t_back,
                cti_required_s=cti_required_s,
                status="FAIL",
                reason=(
                    f"Sensitivity failure: fault current ({ik_ka:.2f} kA) insufficient to trip "
                    f"primary (t={t_prim}) or backup (t={t_back}) relay."
                ),
            ))
            continue

        cti_actual = round(t_back - t_prim, 4)
        passed = cti_actual >= cti_required_s
        if not passed:
            any_fail = True

        pair_results.append(RelayCoordinationPairResult(
            primary_relay_id=relay.id,
            backup_relay_id=backup.id,
            fault_bus_id=fault_bus,
            fault_current_ka=ik_ka,
            primary_trip_s=t_prim, trip_curve=curve,
            backup_trip_s=t_back,
            cti_actual_s=cti_actual,
            cti_required_s=cti_required_s,
            status="PASS" if passed else "FAIL",
            reason=(
                f"Selectivity satisfied: CTI = {cti_actual:.3f} s >= {cti_required_s:.3f} s "
                f"(primary={t_prim:.3f}s, backup={t_back:.3f}s @ {backup_bus})."
                if passed
                else f"Coordination margin insufficient: CTI = {cti_actual:.3f} s < {cti_required_s:.3f} s."
            ),
        ))

    if not pair_results:
        overall = "NOT_APPLICABLE"
    elif any_fail:
        overall = "FAIL"
    elif any_unknown:
        overall = "UNKNOWN"
    else:
        overall = "PASS"

    return ProtectionCoordinationReport(
        input_model_hash=network.compute_model_hash(),
        cti_required_s=cti_required_s,
        relay_pairs=pair_results,
        overall_status=overall,
        assumptions=[
            "Evaluated at maximum 3-phase through-fault current on protected bus.",
            "Voltage-ratio current referral applied between MV and LV relays.",
        ],
    )
