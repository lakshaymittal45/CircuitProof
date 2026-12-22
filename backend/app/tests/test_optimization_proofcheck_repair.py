"""Tests for Architecture Generation, Pyomo+HiGHS Optimization, ProofCheck, DAG, Repair, and OpenDSS."""

from copy import deepcopy

from app.engineering.architecture_generation.generator import generate_candidate_architectures
from app.engineering.benchmarks_loader import load_ieee_benchmark
from app.engineering.dependency_tracking.dag import compute_invalidation_diff
from app.engineering.opendss_adapter.adapter import run_opendss_cross_validation
from app.engineering.optimization.optimizer import run_design_optimization
from app.engineering.repair.engine import generate_repair_proposals
from app.engineering.requirements.spec import QuantityWithUnit, RawRequirementInput, compile_requirements
from app.engineering.verification.proofcheck import VerificationStatus, run_proofcheck


def _demo_spec(n_minus_1: bool = True, budget: float = 450000.0):
    return compile_requirements(
        RawRequirementInput(
            project_name="Industrial Plant Benchmark",
            max_demand=QuantityWithUnit(value=2.0, unit="MW"),
            lv_voltage=QuantityWithUnit(value=415.0, unit="V"),
            mv_voltage=QuantityWithUnit(value=11.0, unit="kV"),
            utility_sc_mva=250.0,
            utility_rx_ratio=0.1,
            transformer_count=2 if n_minus_1 else 1,
            critical_load_percent=40.0,
            backup_generator_required=n_minus_1,
            generator_rating_kva=1500.0,
            n_minus_1_required=n_minus_1,
            max_budget_usd=budget,
            min_power_factor=0.92,
            load_power_factor=0.85,
        )
    )


def test_architecture_generation_and_highs_optimization():
    spec = _demo_spec(n_minus_1=True, budget=850000.0)
    cands = generate_candidate_architectures(spec)
    assert len(cands) >= 3
    assert all(c.validation.is_valid for c in cands)

    opt = run_design_optimization(cands, spec)
    assert opt.status == "optimal"
    assert opt.best_architecture_id is not None
    assert len(opt.ranked_candidates) >= 1
    # Radial single-tx candidate must be rejected for N-1 requirement!
    radial_rej = [r for r in opt.rejected_candidates if r.topology_type == "radial"]
    assert len(radial_rej) == 1


def test_proofcheck_zero_false_pass_policy():
    spec = _demo_spec(n_minus_1=False, budget=300000.0)
    cands = generate_candidate_architectures(spec, requested_topologies=["radial"])
    net = deepcopy(cands[0].network)

    # Remove short-circuit data -> SC-001 & PROT-001 must be UNKNOWN, NEVER PASS!
    net.grid_sources[0].s_sc_max_mva = None
    # Remove cable installation method -> LF-005 must be UNKNOWN, NEVER PASS!
    for c in net.cables:
        c.installation_method = None

    pc = run_proofcheck(net, spec)
    rec_map = {r.rule_code: r for r in pc.records}
    assert rec_map["SC-001"].status == VerificationStatus.UNKNOWN
    assert rec_map["PROT-001"].status == VerificationStatus.UNKNOWN
    assert rec_map["LF-005"].status == VerificationStatus.UNKNOWN
    assert not pc.overall_verified


def test_dependency_dag_selective_invalidation():
    spec = _demo_spec(n_minus_1=True)
    cands = generate_candidate_architectures(spec, requested_topologies=["dual_transformer"])
    net1 = cands[0].network

    # Case A: Edit only a protection relay TMS -> load flow & short circuit MUST be preserved!
    net_rel = deepcopy(net1)
    net_rel.protection_relays[0].tms = 0.45
    diff_rel = compute_invalidation_diff(net1, net_rel)
    assert "protection" in diff_rel.invalidated_analyses
    assert "load_flow" in diff_rel.preserved_analyses
    assert "short_circuit" in diff_rel.preserved_analyses
    assert "PROT-001" in diff_rel.invalidated_rule_codes
    assert "LF-002" in diff_rel.preserved_rule_codes
    assert "SC-001" in diff_rel.preserved_rule_codes

    # Case B: Edit transformer impedance -> load flow, short circuit, protection invalidated; economics preserved!
    net_tx = deepcopy(net1)
    net_tx.transformers[0].vk_percent = 9.5
    diff_tx = compute_invalidation_diff(net1, net_tx)
    assert "load_flow" in diff_tx.invalidated_analyses
    assert "short_circuit" in diff_tx.invalidated_analyses
    assert "LF-004" in diff_tx.invalidated_rule_codes
    assert "SC-001" in diff_tx.invalidated_rule_codes


def test_automated_design_repair_resolves_transformer_overload():
    spec = _demo_spec(n_minus_1=False, budget=400000.0)
    cands = generate_candidate_architectures(spec, requested_topologies=["radial"])
    net = deepcopy(cands[0].network)

    # Deliberately introduce severe transformer overload violation (500 kVA for 2 MW load!)
    net.transformers[0].sn_mva = 0.5
    net.transformers[0].unit_cost_usd = 24000.0
    pc_before = run_proofcheck(net, spec)
    assert pc_before.counts["FAIL"] >= 1
    assert any(r.rule_code == "LF-004" and r.status == VerificationStatus.FAIL for r in pc_before.records)

    repairs = generate_repair_proposals(net, spec, current_proofcheck=pc_before)
    assert len(repairs.proposals) >= 1
    best = repairs.proposals[0]
    assert best.resolved_violation
    assert best.repaired_proofcheck.counts["FAIL"] < pc_before.counts["FAIL"]


def test_opendss_cross_validation_ieee33():
    net = load_ieee_benchmark("ieee_33")
    cv = run_opendss_cross_validation(net, tolerance_pu=0.005)
    assert cv.pandapower_converged
    assert cv.opendss_converged
    assert cv.max_voltage_diff_pu < 0.005
    assert cv.agreement_within_tolerance
