"""Automated Engineering Design Repair Engine.

When ProofCheck identifies FAIL rules, generates candidate engineering mutations
on isolated temporary copies of the network, re-simulates and re-verifies each
candidate, computes CAPEX impact, and presents ranked repairs for engineer approval.
NEVER overwrites the active design automatically and NEVER relaxes mandatory constraints.
"""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.engineering.canonical_model.catalog import get_catalog_by_category
from app.engineering.canonical_model.model import (
    ElectricalNetwork,
    ParameterSource,
    ShuntCapacitor,
    Transformer,
)
from app.engineering.requirements.spec import EngineeringSpecification
from app.engineering.verification.proofcheck import ProofCheckReport, VerificationStatus, run_proofcheck


class RepairCandidateProposal(BaseModel):
    proposal_id: str
    violated_rule_code: str
    target_component_id: str
    action_type: str
    description: str
    engineering_reason: str
    expected_impact: str
    cost_delta_usd: float
    revised_capex_usd: float
    before_counts: Dict[str, int]
    after_counts: Dict[str, int]
    resolved_violation: bool
    all_checks_passed: bool
    repaired_network: ElectricalNetwork
    repaired_proofcheck: ProofCheckReport


class RepairAnalysisOutput(BaseModel):
    source_model_hash: str
    failed_rules: List[str] = Field(default_factory=list)
    proposals: List[RepairCandidateProposal] = Field(default_factory=list)
    recommended_proposal_id: Optional[str] = None
    notes: List[str] = Field(default_factory=list)


def _total_capex(net: ElectricalNetwork) -> float:
    return round(sum(c.unit_cost_usd for c in net.all_components() if c.unit_cost_usd is not None), 2)


def generate_repair_proposals(
    network: ElectricalNetwork,
    spec: EngineeringSpecification,
    current_proofcheck: Optional[ProofCheckReport] = None,
) -> RepairAnalysisOutput:
    """Diagnose ProofCheck failures and synthesize verified repair proposals."""
    base_pc = current_proofcheck or run_proofcheck(network, spec)
    base_capex = _total_capex(network)
    failed_records = [r for r in base_pc.records if r.status == VerificationStatus.FAIL]
    failed_codes = [r.rule_code for r in failed_records]

    if not failed_records:
        return RepairAnalysisOutput(
            source_model_hash=network.compute_model_hash(),
            failed_rules=[],
            proposals=[],
            notes=["All evaluated ProofCheck rules passed; no repair required."],
        )

    proposals: List[RepairCandidateProposal] = []
    prop_idx = 1

    # 1. Transformer overload (LF-004) or N-1 failure (NET-002 / CONT-001)
    if any(c in failed_codes for c in ("LF-004", "NET-002", "CONT-001")):
        tx_catalog = sorted(get_catalog_by_category("transformer"), key=lambda x: x.rated_capacity)

        # Repair A: Upsize existing overloaded / undersized transformer(s) to viable catalog ratings
        for tx in network.transformers:
            larger = [item for item in tx_catalog if float(item.specifications["sn_mva"]) > tx.sn_mva]
            # Evaluate next step AND largest/required rating tiers so large jumps (e.g., 500 -> 3150 kVA) are always explored
            candidates_tx = larger[:1] + larger[-2:] if len(larger) > 3 else larger
            seen_codes = set()
            for next_tx in candidates_tx:
                if next_tx.catalog_code in seen_codes:
                    continue
                seen_codes.add(next_tx.catalog_code)
                cand = deepcopy(network)
                cand.version = network.version + 1
                target = next(t for t in cand.transformers if t.id == tx.id)
                old_cost = target.unit_cost_usd or 0.0
                target.sn_mva = float(next_tx.specifications["sn_mva"])
                target.vk_percent = float(next_tx.specifications["vk_percent"])
                target.vkr_percent = float(next_tx.specifications["vkr_percent"])
                target.pfe_kw = float(next_tx.specifications["pfe_kw"])
                target.catalog_code = next_tx.catalog_code
                target.name = f"{target.id} ({next_tx.rated_capacity:.0f} kVA)"
                target.unit_cost_usd = next_tx.unit_cost_usd
                target.parameter_source = ParameterSource.CATALOG

                recheck = run_proofcheck(cand, spec)
                new_capex = _total_capex(cand)
                resolved = all(
                    r.status == VerificationStatus.PASS
                    for r in recheck.records
                    if r.rule_code == "LF-004"
                )
                proposals.append(RepairCandidateProposal(
                    proposal_id=f"REP-{prop_idx:03d}",
                    violated_rule_code="LF-004",
                    target_component_id=tx.id,
                    action_type="upsize_transformer",
                    description=f"Upsize {tx.id} from {tx.sn_mva*1000:.0f} kVA to {next_tx.rated_capacity:.0f} kVA ({next_tx.catalog_code}).",
                    engineering_reason="Increases transformer thermal rating to bring steady-state and/or post-contingency loading within permitted threshold.",
                    expected_impact="Reduces transformer % loading and voltage drop across secondary bus.",
                    cost_delta_usd=round(next_tx.unit_cost_usd - old_cost, 2),
                    revised_capex_usd=new_capex,
                    before_counts=base_pc.counts,
                    after_counts=recheck.counts,
                    resolved_violation=resolved,
                    all_checks_passed=recheck.overall_verified,
                    repaired_network=cand,
                    repaired_proofcheck=recheck,
                ))
                prop_idx += 1

        # Repair B: Add parallel redundant transformer if only 1 transformer exists (resolves N-1 / overload)
        if len(network.transformers) == 1:
            ref_tx = network.transformers[0]
            # Pick a catalog unit matching ref_tx or next larger if N-1 needs full load
            total_mw = sum(load.p_mw * load.demand_factor for load in network.loads if load.in_service)
            req_kva = (total_mw * 1000.0 / max(spec.load_power_factor, 0.7)) / (spec.constraints.max_transformer_loading_percent / 100.0)
            chosen_tx = next((t for t in tx_catalog if t.rated_capacity >= req_kva), tx_catalog[-1])
            cand = deepcopy(network)
            cand.version = network.version + 1
            # Ensure primary ref_tx also matches chosen_tx for parallel impedance compatibility
            t0 = cand.transformers[0]
            old_t0_cost = t0.unit_cost_usd or 0.0
            t0.sn_mva = float(chosen_tx.specifications["sn_mva"])
            t0.vk_percent = float(chosen_tx.specifications["vk_percent"])
            t0.vkr_percent = float(chosen_tx.specifications["vkr_percent"])
            t0.pfe_kw = float(chosen_tx.specifications["pfe_kw"])
            t0.catalog_code = chosen_tx.catalog_code
            t0.name = f"{t0.id} ({chosen_tx.rated_capacity:.0f} kVA)"
            t0.unit_cost_usd = chosen_tx.unit_cost_usd

            t2 = Transformer(
                id="TX_2",
                name=f"TX_2 ({chosen_tx.rated_capacity:.0f} kVA)",
                voltage_level_kv=t0.voltage_level_kv,
                hv_bus_id=t0.hv_bus_id,
                lv_bus_id=t0.lv_bus_id,
                sn_mva=float(chosen_tx.specifications["sn_mva"]),
                vn_hv_kv=t0.vn_hv_kv,
                vn_lv_kv=t0.vn_lv_kv,
                vk_percent=float(chosen_tx.specifications["vk_percent"]),
                vkr_percent=float(chosen_tx.specifications["vkr_percent"]),
                pfe_kw=float(chosen_tx.specifications["pfe_kw"]),
                i0_percent=float(chosen_tx.specifications["i0_percent"]),
                vector_group=t0.vector_group,
                cooling_type=t0.cooling_type,
                max_loading_percent=t0.max_loading_percent,
                catalog_code=chosen_tx.catalog_code,
                parameter_source=ParameterSource.CATALOG,
                unit_cost_usd=chosen_tx.unit_cost_usd,
            )
            cand.transformers.append(t2)
            recheck = run_proofcheck(cand, spec)
            new_capex = _total_capex(cand)
            resolved = all(
                r.status == VerificationStatus.PASS
                for r in recheck.records
                if r.rule_code in ("LF-004", "NET-002", "CONT-001")
            )
            proposals.append(RepairCandidateProposal(
                proposal_id=f"REP-{prop_idx:03d}",
                violated_rule_code="CONT-001" if "CONT-001" in failed_codes else "LF-004",
                target_component_id=ref_tx.id,
                action_type="add_parallel_transformer",
                description=f"Install parallel redundant transformer TX_2 ({chosen_tx.rated_capacity:.0f} kVA, matched {chosen_tx.catalog_code}).",
                engineering_reason="Provides N-1 transformer redundancy and halves normal operating transformer loading.",
                expected_impact="Splits load 50/50 in normal operation and survives single transformer outage.",
                cost_delta_usd=round((2 * chosen_tx.unit_cost_usd) - old_t0_cost, 2),
                revised_capex_usd=new_capex,
                before_counts=base_pc.counts,
                after_counts=recheck.counts,
                resolved_violation=resolved,
                all_checks_passed=recheck.overall_verified,
                repaired_network=cand,
                repaired_proofcheck=recheck,
            ))
            prop_idx += 1

    # 2. Cable thermal overload (LF-005) or Voltage limit violation (LF-002)
    if any(c in failed_codes for c in ("LF-005", "LF-002")):
        cables_cat = sorted(get_catalog_by_category("cable"), key=lambda x: x.rated_capacity)
        for cbl in network.cables:
            larger = [
                x for x in cables_cat
                if abs(x.voltage_rating_kv - cbl.voltage_level_kv) < 0.5
                and float(x.specifications["cross_section_mm2"]) > (cbl.cross_section_mm2 or 0)
            ]
            if larger:
                next_c = larger[0]
                cand = deepcopy(network)
                cand.version = network.version + 1
                target = next(c for c in cand.cables if c.id == cbl.id)
                old_cost = target.unit_cost_usd or 0.0
                target.r_ohm_per_km = float(next_c.specifications["r_ohm_per_km"])
                target.x_ohm_per_km = float(next_c.specifications["x_ohm_per_km"])
                target.cross_section_mm2 = float(next_c.specifications["cross_section_mm2"])
                target.max_i_ka = round((float(next_c.specifications["base_ampacity_a"]) * target.derating_factor) / 1000.0, 4)
                target.catalog_code = next_c.catalog_code
                new_cost = round(next_c.unit_cost_usd * (target.length_km * 1000.0) * target.parallel_runs, 2)
                target.unit_cost_usd = new_cost

                recheck = run_proofcheck(cand, spec)
                resolved = all(
                    r.status == VerificationStatus.PASS
                    for r in recheck.records
                    if r.rule_code in ("LF-005", "LF-002")
                )
                proposals.append(RepairCandidateProposal(
                    proposal_id=f"REP-{prop_idx:03d}",
                    violated_rule_code="LF-005",
                    target_component_id=cbl.id,
                    action_type="upsize_cable",
                    description=f"Upsize cable {cbl.id} to {target.parallel_runs}x {target.cross_section_mm2:.0f} mm² ({next_c.catalog_code}).",
                    engineering_reason="Increases ampacity and lowers conductor resistance/impedance.",
                    expected_impact="Reduces feeder thermal loading and feeder voltage drop.",
                    cost_delta_usd=round(new_cost - old_cost, 2),
                    revised_capex_usd=_total_capex(cand),
                    before_counts=base_pc.counts,
                    after_counts=recheck.counts,
                    resolved_violation=resolved,
                    all_checks_passed=recheck.overall_verified,
                    repaired_network=cand,
                    repaired_proofcheck=recheck,
                ))
                prop_idx += 1
            else:
                # Add a parallel cable run
                cand = deepcopy(network)
                cand.version = network.version + 1
                target = next(c for c in cand.cables if c.id == cbl.id)
                old_cost = target.unit_cost_usd or 0.0
                target.parallel_runs += 1
                new_cost = round(old_cost * (target.parallel_runs / max(1, target.parallel_runs - 1)), 2)
                target.unit_cost_usd = new_cost

                recheck = run_proofcheck(cand, spec)
                resolved = all(
                    r.status == VerificationStatus.PASS
                    for r in recheck.records
                    if r.rule_code in ("LF-005", "LF-002")
                )
                proposals.append(RepairCandidateProposal(
                    proposal_id=f"REP-{prop_idx:03d}",
                    violated_rule_code="LF-005",
                    target_component_id=cbl.id,
                    action_type="add_parallel_cable_run",
                    description=f"Add parallel run to {cbl.id} (total {target.parallel_runs} runs).",
                    engineering_reason="Halves current per conductor and reduces voltage drop.",
                    expected_impact="Doubles thermal capacity of feeder.",
                    cost_delta_usd=round(new_cost - old_cost, 2),
                    revised_capex_usd=_total_capex(cand),
                    before_counts=base_pc.counts,
                    after_counts=recheck.counts,
                    resolved_violation=resolved,
                    all_checks_passed=recheck.overall_verified,
                    repaired_network=cand,
                    repaired_proofcheck=recheck,
                ))
                prop_idx += 1

    # 3. Low Power Factor (LF-006) -> Add Shunt Capacitor Bank
    if "LF-006" in failed_codes:
        lv_buses = [b for b in network.buses if b.voltage_level_kv < 1.0]
        target_bus = lv_buses[0] if lv_buses else network.buses[-1]
        total_p_mw = sum(load.p_mw * load.demand_factor for load in network.loads if load.in_service)
        total_q_mvar = sum(load.q_mvar * load.demand_factor for load in network.loads if load.in_service)
        s_mva = math.hypot(total_p_mw, total_q_mvar)
        cur_pf = (total_p_mw / s_mva) if s_mva > 1e-6 else 0.85
        target_pf = spec.constraints.min_power_factor
        req_qc_mvar = max(0.1, total_p_mw * (math.tan(math.acos(cur_pf)) - math.tan(math.acos(target_pf))))

        cand = deepcopy(network)
        cand.version = network.version + 1
        cap_cost = round(req_qc_mvar * 1000.0 * 30.0, 2)
        cand.shunt_capacitors.append(ShuntCapacitor(
            id=f"CAP_REPAIR_{len(cand.shunt_capacitors)+1}",
            name=f"APFC Capacitor Bank ({req_qc_mvar*1000:.0f} kvar)",
            voltage_level_kv=target_bus.voltage_level_kv,
            bus_id=target_bus.id,
            q_mvar=round(req_qc_mvar, 4),
            steps=6,
            step_active=6,
            parameter_source=ParameterSource.CALCULATED,
            unit_cost_usd=cap_cost,
        ))
        recheck = run_proofcheck(cand, spec)
        resolved = all(r.status == VerificationStatus.PASS for r in recheck.records if r.rule_code == "LF-006")
        proposals.append(RepairCandidateProposal(
            proposal_id=f"REP-{prop_idx:03d}",
            violated_rule_code="LF-006",
            target_component_id=target_bus.id,
            action_type="add_capacitor_bank",
            description=f"Add {req_qc_mvar*1000:.0f} kvar APFC capacitor bank at {target_bus.id}.",
            engineering_reason="Compensates inductive reactive load using Q_c = P(tan φ1 - tan φ2).",
            expected_impact="Improves facility power factor above minimum threshold and reduces reactive feeder current.",
            cost_delta_usd=cap_cost,
            revised_capex_usd=_total_capex(cand),
            before_counts=base_pc.counts,
            after_counts=recheck.counts,
            resolved_violation=resolved,
            all_checks_passed=recheck.overall_verified,
            repaired_network=cand,
            repaired_proofcheck=recheck,
        ))
        prop_idx += 1

    # 4. Breaker Interrupting Duty Failure (SC-001) -> Upgrade Breaker
    if "SC-001" in failed_codes:
        breakers_cat = sorted(get_catalog_by_category("breaker"), key=lambda x: float(x.specifications["breaking_capacity_ka"]))
        for cb in network.circuit_breakers:
            higher = [b for b in breakers_cat if abs(b.voltage_rating_kv - cb.voltage_level_kv) < 0.5 and float(b.specifications["breaking_capacity_ka"]) > cb.breaking_capacity_ka]
            if higher:
                up = higher[0]
                cand = deepcopy(network)
                cand.version = network.version + 1
                target = next(b for b in cand.circuit_breakers if b.id == cb.id)
                old_cost = target.unit_cost_usd or 0.0
                target.breaking_capacity_ka = float(up.specifications["breaking_capacity_ka"])
                target.rated_current_a = max(target.rated_current_a, float(up.specifications["rated_current_a"]))
                target.catalog_code = up.catalog_code
                target.unit_cost_usd = up.unit_cost_usd
                recheck = run_proofcheck(cand, spec)
                resolved = all(r.status == VerificationStatus.PASS for r in recheck.records if r.rule_code == "SC-001")
                proposals.append(RepairCandidateProposal(
                    proposal_id=f"REP-{prop_idx:03d}",
                    violated_rule_code="SC-001",
                    target_component_id=cb.id,
                    action_type="upgrade_breaker_icu",
                    description=f"Upgrade breaker {cb.id} interrupting rating to {target.breaking_capacity_ka:.1f} kA ({up.catalog_code}).",
                    engineering_reason="Increases short-circuit breaking capacity Icu above bus fault current Ik''.",
                    expected_impact="Resolves IEC 60947-2 breaker duty failure.",
                    cost_delta_usd=round(up.unit_cost_usd - old_cost, 2),
                    revised_capex_usd=_total_capex(cand),
                    before_counts=base_pc.counts,
                    after_counts=recheck.counts,
                    resolved_violation=resolved,
                    all_checks_passed=recheck.overall_verified,
                    repaired_network=cand,
                    repaired_proofcheck=recheck,
                ))
                prop_idx += 1
                break

    # 5. Relay Coordination Failure (PROT-001) -> Tune upstream relay TMS
    if "PROT-001" in failed_codes:
        for rel in network.protection_relays:
            if rel.upstream_relay_id:
                cand = deepcopy(network)
                cand.version = network.version + 1
                up_rel = next((r for r in cand.protection_relays if r.id == rel.upstream_relay_id), None)
                if up_rel:
                    up_rel.tms = round(min(5.0, up_rel.tms + 0.25), 2)
                    recheck = run_proofcheck(cand, spec)
                    resolved = all(r.status == VerificationStatus.PASS for r in recheck.records if r.rule_code == "PROT-001")
                    proposals.append(RepairCandidateProposal(
                        proposal_id=f"REP-{prop_idx:03d}",
                        violated_rule_code="PROT-001",
                        target_component_id=up_rel.id,
                        action_type="adjust_relay_tms",
                        description=f"Increase upstream relay {up_rel.id} TMS to {up_rel.tms:.2f}.",
                        engineering_reason="Increases backup relay operating time to establish required Coordination Time Interval (CTI).",
                        expected_impact="Restores primary/backup IDMT selectivity without additional hardware cost.",
                        cost_delta_usd=0.0,
                        revised_capex_usd=base_capex,
                        before_counts=base_pc.counts,
                        after_counts=recheck.counts,
                        resolved_violation=resolved,
                        all_checks_passed=recheck.overall_verified,
                        repaired_network=cand,
                        repaired_proofcheck=recheck,
                    ))
                    prop_idx += 1
                    break

    # Sort proposals: first those that pass all checks, then resolved violation, then lowest cost delta
    proposals.sort(key=lambda p: (not p.all_checks_passed, not p.resolved_violation, p.cost_delta_usd))
    recommended = proposals[0].proposal_id if proposals else None

    return RepairAnalysisOutput(
        source_model_hash=network.compute_model_hash(),
        failed_rules=failed_codes,
        proposals=proposals,
        recommended_proposal_id=recommended,
        notes=[
            "All repair proposals were evaluated on isolated temporary network versions; active design remains untouched pending engineer approval."
        ],
    )
