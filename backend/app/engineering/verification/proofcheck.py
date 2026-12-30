"""ProofCheck — Proof-Carrying Electrical Verification Engine.

Combines Z3 SMT formal discrete/topological verification with numerical
solver constraint verification and cryptographic provenance hashing.

STRICT INVARIANT: Missing data or non-converged solver outputs NEVER yield PASS.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import z3
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.contingency.analyzer import ContingencyAnalysisReport, run_n_minus_1_contingency
from app.engineering.load_flow.solver import LoadFlowOutput, run_load_flow
from app.engineering.network_validation.validator import validate_network
from app.engineering.protection.coordinator import ProtectionCoordinationReport, analyze_protection_coordination
from app.engineering.requirements.spec import EngineeringSpecification
from app.engineering.short_circuit.calculator import ShortCircuitOutput, run_short_circuit


class VerificationStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    PENDING = "PENDING"


class VerificationRuleMeta(BaseModel):
    rule_code: str
    category: str
    title: str
    standard_id: Optional[str] = None
    standard_clause: Optional[str] = None
    mathematical_condition: str
    required_inputs: List[str]


RULE_REGISTRY: List[VerificationRuleMeta] = [
    VerificationRuleMeta(
        rule_code="NET-001",
        category="network",
        title="Source-to-Load Energization (Z3 Graph Path)",
        standard_id="IEC 60364",
        standard_clause="Part 1 / Topology",
        mathematical_condition="∀ l ∈ CriticalLoads: ∃ path(ActiveSource -> l)",
        required_inputs=["buses", "grid_sources", "transformers", "cables", "loads"],
    ),
    VerificationRuleMeta(
        rule_code="NET-002",
        category="network",
        title="Structural Redundancy for N-1 Requirement (Z3)",
        standard_id="IEEE 493 / Industrial Reliability",
        standard_clause="N-1 Path Availability",
        mathematical_condition="N1_required => (|Transformers| >= 2) ∨ (|BackupGenerators| >= 1)",
        required_inputs=["transformers", "generators", "reliability.n_minus_1_required"],
    ),
    VerificationRuleMeta(
        rule_code="NET-003",
        category="network",
        title="Breaker Voltage & Rating Compatibility (Z3)",
        standard_id="IEC 60947",
        standard_clause="Rated Voltage & Current",
        mathematical_condition="∀ cb ∈ Breakers: V_cb ≈ V_bus ∧ I_rated_cb > 0",
        required_inputs=["circuit_breakers", "buses"],
    ),
    VerificationRuleMeta(
        rule_code="LF-001",
        category="load_flow",
        title="AC Power Flow Convergence",
        standard_id="Numerical Solver Gate",
        mathematical_condition="pandapower.runpp.converged == True",
        required_inputs=["canonical_network"],
    ),
    VerificationRuleMeta(
        rule_code="LF-002",
        category="load_flow",
        title="Permissible Bus Voltage Range",
        standard_id="IEC 60038 / IEC 60364-5-52",
        mathematical_condition="∀ b ∈ EnergizedBuses: v_min_pu <= V_b <= v_max_pu",
        required_inputs=["bus_voltages", "constraints.v_min_pu", "constraints.v_max_pu"],
    ),
    VerificationRuleMeta(
        rule_code="LF-003",
        category="load_flow",
        title="Network Active and Reactive Power Balance",
        standard_id="Conservation of Power",
        mathematical_condition="|ΔP| < 0.001 MW and |ΔQ| < 0.001 MVAr",
        required_inputs=["power_balance"],
    ),
    VerificationRuleMeta(
        rule_code="LF-004",
        category="load_flow",
        title="Transformer Thermal Loading Limit",
        standard_id="IEC 60076-7",
        mathematical_condition="∀ tx ∈ Transformers: loading_% <= max_transformer_loading_%",
        required_inputs=["transformer_loadings", "constraints.max_transformer_loading_percent"],
    ),
    VerificationRuleMeta(
        rule_code="LF-005",
        category="load_flow",
        title="Feeder Cable Thermal Loading Limit",
        standard_id="IEC 60364-5-52",
        mathematical_condition="∀ c ∈ Cables: I_c <= I_z_derated * (max_loading_%/100)",
        required_inputs=["branch_loadings", "constraints.max_cable_loading_percent"],
    ),
    VerificationRuleMeta(
        rule_code="LF-006",
        category="load_flow",
        title="Facility Power Factor Requirement",
        standard_id="Utility Tariff / IEEE 141",
        mathematical_condition="PF_pcc >= min_power_factor",
        required_inputs=["power_balance.facility_power_factor", "constraints.min_power_factor"],
    ),
    VerificationRuleMeta(
        rule_code="LF-007",
        category="load_flow",
        title="Maximum Active Power Losses",
        standard_id="Energy Efficiency Design Constraint",
        mathematical_condition="(P_loss / P_demand) * 100 <= max_losses_%",
        required_inputs=["power_balance", "constraints.max_losses_percent"],
    ),
    VerificationRuleMeta(
        rule_code="SC-001",
        category="short_circuit",
        title="Circuit Breaker Interrupting Duty (IEC 60909 3-ph)",
        standard_id="IEC 60909 / IEC 60947-2",
        mathematical_condition="∀ cb ∈ Breakers: I_cu_kA >= I_k''_max_kA",
        required_inputs=["grid_sources.s_sc_max_mva", "circuit_breakers"],
    ),
    VerificationRuleMeta(
        rule_code="PROT-001",
        category="protection",
        title="Primary/Backup Overcurrent Relay Selectivity (CTI)",
        standard_id="IEC 60255 / IEEE C37.112",
        mathematical_condition="∀ (rel_p, rel_b): t_backup(I_f) - t_primary(I_f) >= CTI_min",
        required_inputs=["protection_relays", "short_circuit_currents"],
    ),
    VerificationRuleMeta(
        rule_code="CONT-001",
        category="contingency",
        title="Deterministic N-1 Critical Load Survival",
        standard_id="Industrial Reliability Requirement",
        mathematical_condition="∀ outage ∈ N-1: CriticalLoads_energized ∧ no_overloads",
        required_inputs=["reliability.n_minus_1_required", "contingency_analysis"],
    ),
    VerificationRuleMeta(
        rule_code="ECON-001",
        category="economic",
        title="Project Capital Expenditure Budget",
        standard_id="Project Economic Constraint",
        mathematical_condition="CAPEX_USD <= max_budget_usd",
        required_inputs=["estimated_capex_usd", "economics.max_budget_usd"],
    ),
]


class VerificationEvidenceRecord(BaseModel):
    evidence_id: str
    requirement_id: str
    rule_code: str
    category: str
    title: str
    standard_reference: Optional[str] = None
    mathematical_condition: str
    input_model_hash: str
    input_parameters: Dict[str, Any]
    calculation_engine: str
    engine_version: str
    solver_configuration: Dict[str, Any] = Field(default_factory=dict)
    calculation_timestamp: str
    calculated_value: Optional[str] = None
    units: Optional[str] = None
    acceptance_threshold: Optional[str] = None
    tolerance: Optional[str] = None
    numerical_margin: Optional[float] = None
    status: VerificationStatus
    explanation: str
    limitations: List[str] = Field(default_factory=list)
    evidence_hash: str = ""

    def finalize_hash(self) -> "VerificationEvidenceRecord":
        payload = self.model_dump(mode="json", exclude={"evidence_hash", "calculation_timestamp"})
        self.evidence_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return self


class ProofCheckReport(BaseModel):
    input_model_hash: str
    total_rules: int
    counts: Dict[str, int]
    overall_verified: bool
    records: List[VerificationEvidenceRecord]
    certificate_disclaimer: str = (
        "DISCLAIMER: CircuitProof verification records document computational checks against "
        "specified mathematical models and numerical tolerances. They do NOT constitute statutory, "
        "regulatory, or field commissioning certification by a licensed Professional Engineer."
    )


def _z3_check_network(network: ElectricalNetwork, spec: EngineeringSpecification) -> List[VerificationEvidenceRecord]:
    """Use Z3 SMT solver for discrete topological and catalog constraints."""
    ts = datetime.now(timezone.utc).isoformat()
    model_hash = network.compute_model_hash()
    z3_ver = z3.get_version_string()
    records: List[VerificationEvidenceRecord] = []

    val = validate_network(network, allow_disconnected=True)
    energized = set(val.energized_bus_ids)

    # NET-001: Z3 Boolean reachability encoding
    s1 = z3.Solver()
    load_vars = {}
    for ld in network.loads:
        if ld.in_service:
            v = z3.Bool(f"energized_{ld.id}")
            load_vars[ld.id] = (v, ld.is_critical)
            s1.add(v == (ld.bus_id in energized))
    # Assert all loads must be energized
    all_ok_expr = z3.And([v for v, _ in load_vars.values()]) if load_vars else z3.BoolVal(True)
    s1.add(all_ok_expr)
    net1_sat = s1.check() == z3.sat and len(network.loads) > 0 and len(val.errors) == 0

    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-NET001-{model_hash[:8]}",
        requirement_id="REQ-NET-001",
        rule_code="NET-001",
        category="network",
        title="Source-to-Load Energization (Z3 Graph Path)",
        standard_reference="IEC 60364",
        mathematical_condition="∀ l ∈ Loads: ∃ energized path from ActiveSource -> l",
        input_model_hash=model_hash,
        input_parameters={"total_loads": len(network.loads), "energized_buses": len(energized), "topology_errors": len(val.errors)},
        calculation_engine="z3-solver + networkx",
        engine_version=z3_ver,
        calculation_timestamp=ts,
        calculated_value=f"{len(network.loads) - len(val.unenergized_load_ids)}/{len(network.loads)} energized",
        units="loads",
        acceptance_threshold="100% loads energized & 0 topology errors",
        status=VerificationStatus.PASS if net1_sat else VerificationStatus.FAIL,
        explanation=(
            "Z3 SAT confirmed all in-service loads have valid energized supply paths and zero topology errors."
            if net1_sat
            else f"Topology/energization failure: errors={[e.message for e in val.errors]}, unenergized={val.unenergized_load_ids}"
        ),
        limitations=["Steady-state connectivity check; does not verify dynamic switching transients."],
    ).finalize_hash())

    # NET-002: Structural redundancy via Z3
    if not spec.reliability.n_minus_1_required:
        net2_status = VerificationStatus.NOT_APPLICABLE
        net2_exp = "N-1 redundancy not required by project specification."
    else:
        s2 = z3.Solver()
        tx_count = z3.Int("tx_count")
        gen_count = z3.Int("gen_count")
        n1_req = z3.Bool("n1_req")
        s2.add(tx_count == len([t for t in network.transformers if t.in_service]))
        s2.add(gen_count == len(network.generators))
        s2.add(n1_req == True)  # noqa: E712
        s2.add(z3.Implies(n1_req, z3.Or(tx_count >= 2, gen_count >= 1)))
        sat = s2.check() == z3.sat
        net2_status = VerificationStatus.PASS if sat else VerificationStatus.FAIL
        net2_exp = (
            f"Z3 confirmed structural redundancy: {len(network.transformers)} transformers, {len(network.generators)} backup generators."
            if sat
            else "Z3 structural check FAILED: single transformer with no backup generator cannot satisfy N-1 redundancy."
        )

    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-NET002-{model_hash[:8]}",
        requirement_id="REQ-REL-001",
        rule_code="NET-002",
        category="network",
        title="Structural Redundancy for N-1 Requirement (Z3)",
        standard_reference="IEEE 493",
        mathematical_condition="N1_required => (|Transformers| >= 2) ∨ (|BackupGenerators| >= 1)",
        input_model_hash=model_hash,
        input_parameters={"n_minus_1_required": spec.reliability.n_minus_1_required, "tx_count": len(network.transformers), "gen_count": len(network.generators)},
        calculation_engine="z3-solver",
        engine_version=z3_ver,
        calculation_timestamp=ts,
        calculated_value=f"{len(network.transformers)} tx / {len(network.generators)} gen",
        units="units",
        acceptance_threshold=">=2 transformers or >=1 backup generator when N-1 required",
        status=net2_status,
        explanation=net2_exp,
        limitations=["Structural prerequisite only; full N-1 power flow survival evaluated in CONT-001."],
    ).finalize_hash())

    # NET-003: Breaker voltage compatibility via Z3
    bus_v = {b.id: b.voltage_level_kv for b in network.buses}
    s3 = z3.Solver()
    mismatch_cbs = []
    for cb in network.circuit_breakers:
        bv = bus_v.get(cb.bus_id, -1.0)
        v_ok = z3.Bool(f"cb_v_ok_{cb.id}")
        s3.add(v_ok == (abs(cb.voltage_level_kv - bv) < 0.05 * max(bv, 0.1)))
        s3.add(v_ok)
        if abs(cb.voltage_level_kv - bv) >= 0.05 * max(bv, 0.1):
            mismatch_cbs.append(cb.id)
    if not network.circuit_breakers:
        cb_status = VerificationStatus.UNKNOWN
        cb_exp = "No circuit breakers modeled; cannot verify breaker compatibility."
    elif s3.check() == z3.sat:
        cb_status = VerificationStatus.PASS
        cb_exp = f"Z3 verified all {len(network.circuit_breakers)} circuit breakers match their bus voltage ratings."
    else:
        cb_status = VerificationStatus.FAIL
        cb_exp = f"Breaker voltage mismatches detected: {mismatch_cbs}."

    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-NET003-{model_hash[:8]}",
        requirement_id="REQ-PROT-CB",
        rule_code="NET-003",
        category="network",
        title="Breaker Voltage & Rating Compatibility (Z3)",
        standard_reference="IEC 60947",
        mathematical_condition="∀ cb ∈ Breakers: V_cb ≈ V_bus",
        input_model_hash=model_hash,
        input_parameters={"breaker_count": len(network.circuit_breakers)},
        calculation_engine="z3-solver",
        engine_version=z3_ver,
        calculation_timestamp=ts,
        calculated_value=f"{len(network.circuit_breakers) - len(mismatch_cbs)}/{len(network.circuit_breakers)} compatible",
        units="breakers",
        acceptance_threshold="100% voltage compatibility",
        status=cb_status,
        explanation=cb_exp,
    ).finalize_hash())

    return records


def _thermal_check(devices, readings, limit, unknown=None):
    limits = {o.id: min(limit, o.max_loading_percent) for o in devices if o.in_service}
    if not limits:
        return VerificationStatus.NOT_APPLICABLE, None, None, "No in-service equipment.", limits
    missing = (unknown or set()) | (limits.keys() - readings.keys())
    margins = {name: threshold - readings[name] for name, threshold in limits.items() if name not in missing}
    failed = [f"{name} {readings[name]:.6f}% > {limits[name]:g}%" for name, m in margins.items() if m < 0]
    status = VerificationStatus.FAIL if failed else VerificationStatus.UNKNOWN if missing else VerificationStatus.PASS
    message = ", ".join(failed) if failed else "Checked against the lower of project and device limits."
    if missing:
        message += f" Missing measurements or cable installation data for {sorted(missing)}."
    peak = max((readings[name] for name in margins), default=None)
    return status, None if peak is None else f"{peak:.6f}", min(margins.values(), default=None), message, limits


def run_proofcheck(
    network: ElectricalNetwork,
    spec: EngineeringSpecification,
    estimated_capex_usd: Optional[float] = None,
    lf_output: Optional[LoadFlowOutput] = None,
    sc_output: Optional[ShortCircuitOutput] = None,
    prot_output: Optional[ProtectionCoordinationReport] = None,
    cont_output: Optional[ContingencyAnalysisReport] = None,
) -> ProofCheckReport:
    """Execute complete ProofCheck verification across all engineering rules."""
    ts = datetime.now(timezone.utc).isoformat()
    model_hash = network.compute_model_hash()

    for supplied in (lf_output, sc_output, prot_output, cont_output):
        if supplied is not None and supplied.input_model_hash != model_hash:
            raise ValueError("Study results belong to a different model version.")
    if prot_output and prot_output.cti_required_s != spec.protection.coordination_time_margin_s:
        raise ValueError("Protection results use a different coordination margin.")
    lf = lf_output or run_load_flow(
        network,
        v_min_override_pu=spec.constraints.v_min_pu,
        v_max_override_pu=spec.constraints.v_max_pu,
    )
    sc = sc_output or run_short_circuit(network)
    prot = prot_output or analyze_protection_coordination(
        network, sc, cti_required_s=spec.protection.coordination_time_margin_s
    )
    cont = cont_output or (run_n_minus_1_contingency(network) if spec.reliability.n_minus_1_required else None)

    records: List[VerificationEvidenceRecord] = []
    records.extend(_z3_check_network(network, spec))

    # LF-001: Convergence
    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-LF001-{model_hash[:8]}",
        requirement_id="REQ-LF-CONV",
        rule_code="LF-001",
        category="load_flow",
        title="AC Power Flow Convergence",
        mathematical_condition="pandapower.runpp.converged == True",
        input_model_hash=model_hash,
        input_parameters={"algorithm": lf.algorithm},
        calculation_engine=lf.engine_name,
        engine_version=lf.engine_version,
        solver_configuration={"algorithm": lf.algorithm},
        calculation_timestamp=ts,
        calculated_value=str(lf.converged),
        units="boolean",
        acceptance_threshold="True",
        status=VerificationStatus.PASS if lf.converged else VerificationStatus.FAIL,
        explanation="AC Newton-Raphson power flow converged." if lf.converged else f"Power flow failed: {lf.error_message}",
        limitations=lf.limitations,
    ).finalize_hash())

    # Helper when LF did not converge: numerical LF checks CANNOT pass!
    if not lf.converged:
        for code, title, req_id in [
            ("LF-002", "Permissible Bus Voltage Range", "REQ-V-LIM"),
            ("LF-003", "Network Active and Reactive Power Balance", "REQ-PBAL"),
            ("LF-004", "Transformer Thermal Loading Limit", "REQ-TX-LOAD"),
            ("LF-005", "Feeder Cable Thermal Loading Limit", "REQ-CBL-LOAD"),
            ("LF-006", "Facility Power Factor Requirement", "REQ-PF"),
            ("LF-007", "Maximum Active Power Losses", "REQ-LOSS"),
        ]:
            records.append(VerificationEvidenceRecord(
                evidence_id=f"EV-{code.replace('-', '')}-{model_hash[:8]}",
                requirement_id=req_id,
                rule_code=code,
                category="load_flow",
                title=title,
                mathematical_condition="Requires converged AC power flow",
                input_model_hash=model_hash,
                input_parameters={},
                calculation_engine=lf.engine_name,
                engine_version=lf.engine_version,
                calculation_timestamp=ts,
                status=VerificationStatus.FAIL,
                explanation="Cannot satisfy requirement because AC power flow did not converge.",
            ).finalize_hash())
    else:
        # LF-002: Bus Voltage Limits
        live_buses = {b.id for b in network.buses if b.in_service}
        readings = {b.bus_id: b.vm_pu for b in lf.bus_voltages if b.bus_id in live_buses}
        vms = list(readings.values())
        min_v = min(vms) if vms else 0.0
        max_v = max(vms) if vms else 0.0
        complete = bool(vms) and readings.keys() == live_buses
        outside = {name: vm for name, vm in readings.items()
                   if not spec.constraints.v_min_pu <= vm <= spec.constraints.v_max_pu}
        v_ok = complete and not outside
        margin_v = min(min_v - spec.constraints.v_min_pu, spec.constraints.v_max_pu - max_v) if complete else None
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF002-{model_hash[:8]}",
            requirement_id="REQ-V-LIM",
            rule_code="LF-002",
            category="load_flow",
            title="Permissible Bus Voltage Range",
            standard_reference="IEC 60038",
            mathematical_condition=f"{spec.constraints.v_min_pu} <= V_pu <= {spec.constraints.v_max_pu}",
            input_model_hash=model_hash,
            input_parameters={"v_min_pu": spec.constraints.v_min_pu, "v_max_pu": spec.constraints.v_max_pu},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=f"[{min_v:.6f}, {max_v:.6f}]" if complete else None,
            units="pu",
            acceptance_threshold=f"[{spec.constraints.v_min_pu}, {spec.constraints.v_max_pu}] pu",
            tolerance="No extra margin",
            numerical_margin=margin_v,
            status=VerificationStatus.PASS if v_ok else VerificationStatus.FAIL if outside else VerificationStatus.UNKNOWN,
            explanation=(
                f"All {len(vms)} buses within voltage window [{spec.constraints.v_min_pu}, {spec.constraints.v_max_pu}] pu."
                if v_ok
                else f"Voltage violations: {outside}" if outside else "Missing active bus voltages."
            ),
        ).finalize_hash())

        # LF-003: Power Balance
        pb = lf.power_balance
        pb_ok = pb is not None and pb.balanced
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF003-{model_hash[:8]}",
            requirement_id="REQ-PBAL",
            rule_code="LF-003",
            category="load_flow",
            title="Network Active and Reactive Power Balance",
            mathematical_condition="|ΔP| < 0.001 MW and |ΔQ| < 0.001 MVAr",
            input_model_hash=model_hash,
            input_parameters={},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=(f"{pb.active_power_mismatch_mw:.7f} MW, {pb.reactive_power_mismatch_mvar:.7f} MVAr"
                              if pb else None),
            units="MW, MVAr",
            acceptance_threshold="Both absolute residuals < 0.001 in their respective units",
            tolerance="0.001 MW, 0.001 MVAr",
            numerical_margin=None,
            status=(VerificationStatus.PASS if pb_ok else VerificationStatus.FAIL if pb else VerificationStatus.UNKNOWN),
            explanation=("Active and reactive power balance satisfied." if pb_ok else
                         "Power balance outside tolerance." if pb else "Missing power balance."),

        ).finalize_hash())

        # LF-004: Transformer Loading
        tx_status, tx_val, tx_margin, tx_exp, tx_limits = _thermal_check(
            network.transformers, {t.transformer_id: t.loading_percent for t in lf.transformer_loadings},
            spec.constraints.max_transformer_loading_percent,
        )
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF004-{model_hash[:8]}",
            requirement_id="REQ-TX-LOAD",
            rule_code="LF-004",
            category="load_flow",
            title="Transformer Thermal Loading Limit",
            standard_reference="IEC 60076-7",
            mathematical_condition=f"loading_% <= min({spec.constraints.max_transformer_loading_percent}, device limit)",
            input_model_hash=model_hash,
            input_parameters={"max_loading_percent": spec.constraints.max_transformer_loading_percent, "effective_limits": tx_limits},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=tx_val,
            units="%",
            acceptance_threshold=f"<= min({spec.constraints.max_transformer_loading_percent}%, device limit)",
            numerical_margin=tx_margin,
            status=tx_status,
            explanation=tx_exp,
        ).finalize_hash())

        # LF-005: Cable Loading
        cbl_status, cbl_val, cbl_margin, cbl_exp, cbl_limits = _thermal_check(
            [*network.cables, *network.lines], {b.branch_id: b.loading_percent for b in lf.branch_loadings},
            spec.constraints.max_cable_loading_percent,
            {c.id for c in network.cables if c.in_service and not c.installation_method},
        )
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF005-{model_hash[:8]}",
            requirement_id="REQ-CBL-LOAD",
            rule_code="LF-005",
            category="load_flow",
            title="Feeder Cable Thermal Loading Limit",
            standard_reference="IEC 60364-5-52",
            mathematical_condition=f"loading_% <= min({spec.constraints.max_cable_loading_percent}, device limit) (derated)",
            input_model_hash=model_hash,
            input_parameters={"max_cable_loading_percent": spec.constraints.max_cable_loading_percent, "effective_limits": cbl_limits},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=cbl_val,
            units="%",
            acceptance_threshold=f"<= min({spec.constraints.max_cable_loading_percent}%, device limit)",
            numerical_margin=cbl_margin,
            status=cbl_status,
            explanation=cbl_exp,
        ).finalize_hash())

        # LF-006: Power Factor
        pf_val = pb.facility_power_factor if pb else None
        if pf_val is None:
            pf_status = VerificationStatus.UNKNOWN
            pf_exp = "Facility PCC power factor unavailable (zero grid apparent power)."
            pf_margin = None
        else:
            pf_ok = pf_val >= spec.constraints.min_power_factor
            pf_status = VerificationStatus.PASS if pf_ok else VerificationStatus.FAIL
            pf_margin = round(pf_val - spec.constraints.min_power_factor, 4)
            pf_exp = (
                f"PCC power factor {pf_val:.4f} >= {spec.constraints.min_power_factor:.2f}."
                if pf_ok
                else f"PCC power factor {pf_val:.4f} < {spec.constraints.min_power_factor:.2f} target."
            )
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF006-{model_hash[:8]}",
            requirement_id="REQ-PF",
            rule_code="LF-006",
            category="load_flow",
            title="Facility Power Factor Requirement",
            mathematical_condition=f"PF_pcc >= {spec.constraints.min_power_factor}",
            input_model_hash=model_hash,
            input_parameters={"min_power_factor": spec.constraints.min_power_factor},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=f"{pf_val:.4f}" if pf_val is not None else None,
            units="cos(phi)",
            acceptance_threshold=f">= {spec.constraints.min_power_factor}",
            numerical_margin=pf_margin,
            status=pf_status,
            explanation=pf_exp,
        ).finalize_hash())

        # LF-007: Losses
        if spec.constraints.max_losses_percent is None:
            loss_status = VerificationStatus.NOT_APPLICABLE
            loss_val, loss_margin, loss_exp = None, None, "No maximum loss limit specified."
        elif pb and pb.total_load_mw > 0:
            loss_pct = (pb.total_losses_mw / pb.total_load_mw) * 100.0
            loss_ok = loss_pct <= spec.constraints.max_losses_percent
            loss_status = VerificationStatus.PASS if loss_ok else VerificationStatus.FAIL
            loss_val = f"{loss_pct:.3f}"
            loss_margin = round(spec.constraints.max_losses_percent - loss_pct, 3)
            loss_exp = f"Network active losses {loss_pct:.3f}% vs max {spec.constraints.max_losses_percent:.2f}%."
        else:
            loss_status = VerificationStatus.UNKNOWN
            loss_val, loss_margin, loss_exp = None, None, "Cannot compute loss percentage with zero load."
        records.append(VerificationEvidenceRecord(
            evidence_id=f"EV-LF007-{model_hash[:8]}",
            requirement_id="REQ-LOSS",
            rule_code="LF-007",
            category="load_flow",
            title="Maximum Active Power Losses",
            mathematical_condition=f"losses_% <= {spec.constraints.max_losses_percent}",
            input_model_hash=model_hash,
            input_parameters={"max_losses_percent": spec.constraints.max_losses_percent},
            calculation_engine=lf.engine_name,
            engine_version=lf.engine_version,
            calculation_timestamp=ts,
            calculated_value=loss_val,
            units="%",
            acceptance_threshold=f"<= {spec.constraints.max_losses_percent}%",
            numerical_margin=loss_margin,
            status=loss_status,
            explanation=loss_exp,
        ).finalize_hash())

    # SC-001: Short-circuit & breaker interrupting duty
    if sc.status == "insufficient_data":
        sc_status = VerificationStatus.UNKNOWN
        sc_val = None
        sc_exp = f"Insufficient fault parameters: {sc.missing_inputs}. Missing data is NEVER treated as PASS."
    elif sc.status != "completed":
        sc_status = VerificationStatus.FAIL
        sc_val = None
        sc_exp = f"Short-circuit calculation failed: {sc.error_message}"
    elif not sc.breaker_checks:
        sc_status = VerificationStatus.UNKNOWN
        sc_val = None
        sc_exp = "No circuit breakers modeled to verify interrupting rating."
    else:
        failed_cbs = [c for c in sc.breaker_checks if c.status == "FAIL"]
        unk_cbs = [c for c in sc.breaker_checks if c.status == "UNKNOWN"]
        max_ik = max((b.ikss_max_ka or 0.0) for b in sc.bus_faults) if sc.bus_faults else 0.0
        sc_val = f"{max_ik:.3f}"
        if failed_cbs:
            sc_status = VerificationStatus.FAIL
            sc_exp = f"Breaker duty failure: {[c.reason for c in failed_cbs]}"
        elif unk_cbs:
            sc_status = VerificationStatus.UNKNOWN
            sc_exp = f"Incomplete breaker checks: {[c.reason for c in unk_cbs]}"
        else:
            sc_status = VerificationStatus.PASS
            sc_exp = f"All {len(sc.breaker_checks)} breakers exceed max 3-ph fault current (max Ik''={max_ik:.3f} kA)."

    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-SC001-{model_hash[:8]}",
        requirement_id="REQ-SC-DUTY",
        rule_code="SC-001",
        category="short_circuit",
        title="Circuit Breaker Interrupting Duty (IEC 60909 3-ph)",
        standard_reference="IEC 60909 / IEC 60947-2",
        mathematical_condition="∀ cb ∈ Breakers: I_cu >= I_k''_max",
        input_model_hash=model_hash,
        input_parameters={"missing_inputs": sc.missing_inputs},
        calculation_engine=sc.engine_name,
        engine_version=sc.engine_version,
        calculation_timestamp=ts,
        calculated_value=sc_val,
        units="kA",
        acceptance_threshold="I_cu >= I_k''_max for all breakers",
        status=sc_status,
        explanation=sc_exp,
        limitations=sc.limitations,
    ).finalize_hash())

    # PROT-001: Protection Coordination
    prot_status_map = {
        "PASS": VerificationStatus.PASS,
        "FAIL": VerificationStatus.FAIL,
        "UNKNOWN": VerificationStatus.UNKNOWN,
        "NOT_APPLICABLE": VerificationStatus.NOT_APPLICABLE,
    }
    min_cti = min((p.cti_actual_s for p in prot.relay_pairs if p.cti_actual_s is not None), default=None)
    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-PROT001-{model_hash[:8]}",
        requirement_id="REQ-PROT-CTI",
        rule_code="PROT-001",
        category="protection",
        title="Primary/Backup Overcurrent Relay Selectivity (CTI)",
        standard_reference="IEC 60255 / IEEE C37.112",
        mathematical_condition=f"t_backup - t_primary >= {prot.cti_required_s} s",
        input_model_hash=model_hash,
        input_parameters={"cti_required_s": prot.cti_required_s, "pair_count": len(prot.relay_pairs)},
        calculation_engine="CircuitProof IDMT Evaluator",
        engine_version="1.0.0",
        calculation_timestamp=ts,
        calculated_value=f"{min_cti:.3f}" if min_cti is not None else None,
        units="s",
        acceptance_threshold=f">= {prot.cti_required_s} s",
        numerical_margin=round(min_cti - prot.cti_required_s, 3) if min_cti is not None else None,
        status=prot_status_map.get(prot.overall_status, VerificationStatus.UNKNOWN),
        explanation=(
            f"Evaluated {len(prot.relay_pairs)} relay pair(s); min CTI = {min_cti:.3f} s."
            if min_cti is not None
            else "; ".join(prot.assumptions) or "Protection coordination could not be evaluated."
        ),
        limitations=["Evaluated at 3-phase max fault current; instantaneous trip stages and earth-fault curves evaluated separately in future versions."],
    ).finalize_hash())

    # CONT-001: N-1 Contingency
    if not spec.reliability.n_minus_1_required:
        cont_status = VerificationStatus.NOT_APPLICABLE
        cont_val = None
        cont_exp = "N-1 contingency verification not required by specification."
    elif cont is None:
        cont_status = VerificationStatus.PENDING
        cont_val = None
        cont_exp = "N-1 contingency study has not yet been executed."
    else:
        cont_status = VerificationStatus.PASS if cont.n_minus_1_passed else VerificationStatus.FAIL
        cont_val = f"{cont.passed_events}/{cont.total_events} survived"
        failed_ev = [f"{e.outage_element_id}: {e.explanation}" for e in cont.events if e.status != "PASS"]
        cont_exp = (
            f"All {cont.total_events} deterministic N-1 outage events survived with critical loads energized."
            if cont.n_minus_1_passed
            else f"N-1 contingency failure(s): {failed_ev}"
        )
    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-CONT001-{model_hash[:8]}",
        requirement_id="REQ-CONT-N1",
        rule_code="CONT-001",
        category="contingency",
        title="Deterministic N-1 Critical Load Survival",
        mathematical_condition="∀ outage ∈ N-1: CriticalLoads_energized ∧ no_overloads",
        input_model_hash=model_hash,
        input_parameters={"n_minus_1_required": spec.reliability.n_minus_1_required},
        calculation_engine="pandapower + NetworkX",
        engine_version=lf.engine_version,
        calculation_timestamp=ts,
        calculated_value=cont_val,
        units="events",
        acceptance_threshold="100% N-1 events PASS",
        status=cont_status,
        explanation=cont_exp,
        limitations=cont.limitations if cont else [],
    ).finalize_hash())

    # ECON-001: Budget
    capex = estimated_capex_usd
    if capex is None:
        capex = sum(c.unit_cost_usd for c in network.all_components() if c.unit_cost_usd is not None)
    if spec.economics.max_budget_usd is None:
        econ_status = VerificationStatus.NOT_APPLICABLE
        econ_exp = "No maximum CAPEX budget limit specified."
        econ_margin = None
    else:
        econ_ok = capex <= spec.economics.max_budget_usd
        econ_status = VerificationStatus.PASS if econ_ok else VerificationStatus.FAIL
        econ_margin = round(spec.economics.max_budget_usd - capex, 2)
        econ_exp = (
            f"Estimated CAPEX ${capex:,.2f} <= budget ${spec.economics.max_budget_usd:,.2f}."
            if econ_ok
            else f"Estimated CAPEX ${capex:,.2f} exceeds budget ${spec.economics.max_budget_usd:,.2f}."
        )
    records.append(VerificationEvidenceRecord(
        evidence_id=f"EV-ECON001-{model_hash[:8]}",
        requirement_id="REQ-ECON-BUDGET",
        rule_code="ECON-001",
        category="economic",
        title="Project Capital Expenditure Budget",
        mathematical_condition=f"CAPEX_USD <= {spec.economics.max_budget_usd}",
        input_model_hash=model_hash,
        input_parameters={"max_budget_usd": spec.economics.max_budget_usd},
        calculation_engine="CircuitProof Cost Aggregator",
        engine_version="1.0.0",
        calculation_timestamp=ts,
        calculated_value=f"{capex:.2f}",
        units="USD",
        acceptance_threshold=f"<= ${spec.economics.max_budget_usd:,.2f}" if spec.economics.max_budget_usd else "N/A",
        numerical_margin=econ_margin,
        status=econ_status,
        explanation=econ_exp,
        limitations=["Based on illustrative equipment catalog pricing; civil works and installation labor excluded."],
    ).finalize_hash())

    counts = {s.value: 0 for s in VerificationStatus}
    for r in records:
        counts[r.status.value] += 1

    overall_verified = (
        counts["FAIL"] == 0
        and counts["UNKNOWN"] == 0
        and counts["PENDING"] == 0
        and counts["PASS"] > 0
    )

    return ProofCheckReport(
        input_model_hash=model_hash,
        total_rules=len(records),
        counts=counts,
        overall_verified=overall_verified,
        records=records,
    )
