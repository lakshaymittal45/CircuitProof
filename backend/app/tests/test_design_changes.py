import pytest
from app.engineering.adversary import Bounds, evaluate
from app.engineering.architecture_generation.generator import generate_candidate_architectures
from app.engineering.design_changes import propose
from app.engineering.dependency_tracking.dag import compute_invalidation_diff
from app.tests.test_optimization_proofcheck_repair import _demo_spec


def test_catalogue_and_scope():
    spec = _demo_spec(False)
    model = generate_candidate_architectures(spec, ["radial"])[0].network
    draft, _ = propose(model, "Change Transformer T1 to 1.6 MVA")
    assert draft.transformers[0].sn_mva == 1.6 != model.transformers[0].sn_mva
    assert draft.transformers[0].catalog_code == "TX-11-0415-1600"
    assert "SC-001" in compute_invalidation_diff(model, draft).invalidated_rule_codes
    cable = model.cables[0]
    runs, cost = propose(model, f"set {cable.id} to {cable.parallel_runs+1} runs")
    assert cost > 0 and runs.cables[0].parallel_runs == cable.parallel_runs + 1
    with pytest.raises(ValueError):
        propose(model, "change T1 to 10.1 MVA")
    assert (
        len(Bounds(minimum_load_pct=100, maximum_load_pct=100, voltage_delta_pu=0).points(model))
        == 1
    )
    missing = model.model_copy(deep=True)
    missing.cables[0].installation_method = None
    assert evaluate(missing, spec)["unknowns"]
    draft.circuit_breakers[0].closed = False
    assert "LF-002" in compute_invalidation_diff(model, draft).invalidated_rule_codes
    assert evaluate(draft, spec)["outcome"] == "INCONCLUSIVE"


def test_feeder_provenance_and_33_bus_reference():
    import pandapower as pp
    from pandapower.networks import case33bw
    from app.engineering.benchmarks_loader import BENCHMARK_CATALOG, load_ieee_benchmark
    from app.engineering.load_flow.solver import run_load_flow

    for meta in BENCHMARK_CATALOG:
        if meta.case_id != "ieee_33":
            assert meta.provenance == "synthetic"
            assert "Synthetic" in load_ieee_benchmark(meta.case_id).name
    ref = case33bw()
    pp.runpp(ref, numba=False, tolerance_mva=1e-9)
    net = load_ieee_benchmark("ieee_33")
    result = run_load_flow(net)
    assert result.converged and result.power_balance.balanced
    assert len(result.bus_voltages) == 33
    for reading in result.bus_voltages:
        idx = int(reading.bus_id.split("_")[1])
        assert reading.vm_pu == pytest.approx(ref.res_bus.vm_pu.at[idx], abs=1e-5)
    assert min(b.vm_pu for b in result.bus_voltages) == pytest.approx(0.91309, abs=1e-5)
    loss_kw = result.power_balance.total_losses_mw * 1000
    assert loss_kw == pytest.approx(ref.res_line.pl_mw.sum() * 1000, abs=0.01)
    assert loss_kw == pytest.approx(202.68, abs=0.02)


def test_reject_mismatched_evidence_and_check_trials():
    from app.engineering.adversary import sample_with_trials
    from app.engineering.load_flow.solver import run_load_flow
    from app.engineering.verification.proofcheck import run_proofcheck

    spec = _demo_spec(False)
    model = generate_candidate_architectures(spec, ["radial"])[0].network
    original = run_load_flow(model)
    changed, _ = propose(model, "increase load by 10%")
    with pytest.raises(ValueError, match="different model"):
        run_proofcheck(changed, spec, lf_output=original)
    model.cables[0].max_loading_percent = 30
    case = sample_with_trials(model, spec, load_pct=105, voltage_delta_pu=0.01)
    assert len(case["trials"]) == 2
    for trial in case["trials"]:
        revised, delta = propose(model, trial["instruction"])
        compare = evaluate(revised, spec, load_pct=105, voltage_delta_pu=0.01)
        assert trial["scenario_hash"] == compare["scenario_hash"]
        assert trial["cost_delta"] == delta > 0
        assert trial["after_pct"] < trial["before_pct"]


def test_equipment_limit_and_unrounded_voltage():
    from app.engineering.verification.proofcheck import run_proofcheck
    from app.engineering.load_flow.solver import run_load_flow

    spec = _demo_spec(False)
    model = generate_candidate_architectures(spec, ["radial"])[0].network
    spec.constraints.max_cable_loading_percent = 100
    cable = model.cables[0]
    cable.max_loading_percent = 25
    lf = run_load_flow(model)
    spec.constraints.v_min_pu = min(v.vm_pu for v in lf.bus_voltages) + 0.0000001
    pc = run_proofcheck(model, spec, lf_output=lf)
    by_rule = {r.rule_code: r for r in pc.records}
    assert by_rule["LF-002"].status == "FAIL"
    assert by_rule["LF-005"].status == "FAIL"
    assert by_rule["LF-005"].input_parameters["effective_limits"][cable.id] == 25
    sample = evaluate(model, spec)
    assert {v["rule"] for v in sample["violations"]} >= {"LF-002", "LF-005"}


def test_optimizer_respects_revised_project_loading_limit():
    from app.engineering.optimization.optimizer import run_design_optimization

    spec = _demo_spec(False)
    candidates = generate_candidate_architectures(spec, ["radial"])
    spec.constraints.max_cable_loading_percent = 20
    result = run_design_optimization(candidates, spec)
    assert result.status == "infeasible"
    assert any("exceeds 20%" in msg for msg in result.rejected_candidates[0].constraint_violations)
