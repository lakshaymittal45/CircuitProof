from app.engineering.architecture_generation.generator import generate_candidate_architectures
from app.engineering.scenarios.daily import run_day, wind_fraction
from app.engineering.load_flow.solver import run_load_flow
from app.tests.test_optimization_proofcheck_repair import _demo_spec


def test_resource_variants_and_hourly_dispatch():
    spec = _demo_spec(False)
    spec.sources.storage_kind = "pumped_hydro"
    spec.sources.wind_kw = 350
    spec.sources.solar_pv_kw = 120
    spec.transformers.vector_group = "Dyn1"
    spec.transformers.selected_kva = 2500
    split, triple, wind, hybrid = [a.network for a in generate_candidate_architectures(
        spec, ["split_bus", "triple_parallel", "wind_farm", "hybrid_microgrid"])]
    assert not split.switches[0].closed
    assert len(triple.transformers) == 3
    assert wind.static_generators[0].source_kind == "wind"
    assert hybrid.transformers[0].shift_degree == 30
    assert hybrid.transformers[0].sn_mva == 2.5
    assert hybrid.static_generators[0].panel_count == 219
    for net in (split, triple, wind):
        assert run_load_flow(net).converged
    before = hybrid.compute_model_hash()
    rows = run_day(hybrid)
    assert hybrid.compute_model_hash() == before
    assert len(rows) == 24 and all(r["balanced"] for r in rows)
    assert rows[0]["pv"] == 0 < rows[12]["pv"]
    assert rows[10]["storage"] < 0 < rows[17]["storage"]
    assert rows[14]["values"]["BESS_1"]["m³"] > rows[23]["values"]["BESS_1"]["m³"]
    assert all(9.999 <= r["values"]["BESS_1"]["SOC %"] <= 100 for r in rows)
    assert sum(r["storage"] for r in rows[17:]) <= hybrid.battery_storages[0].max_e_mwh * 1000
    assert wind_fraction(2) == wind_fraction(25) == 0
    assert wind_fraction(12) == 1
