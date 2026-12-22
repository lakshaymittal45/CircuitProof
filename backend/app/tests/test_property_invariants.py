"""Property-based tests for canonical electrical model invariants."""

from hypothesis import given, strategies as st

from app.engineering.canonical_model.model import Bus, ElectricalNetwork, GridSource, Load
from app.engineering.requirements.unit_normalizer import normalize_power_to_mw, normalize_voltage_to_kv


@given(
    p_kw=st.floats(min_value=1.0, max_value=50000.0, allow_nan=False, allow_infinity=False),
    v_v=st.floats(min_value=100.0, max_value=35000.0, allow_nan=False, allow_infinity=False),
)
def test_model_hash_stability_and_display_independence(p_kw: float, v_v: float):
    net1 = ElectricalNetwork(
        network_id="PROP_NET",
        name="Property Net",
        buses=[Bus(id="B1", name="Main", voltage_level_kv=normalize_voltage_to_kv(v_v, "V"))],
        grid_sources=[GridSource(id="G1", name="Grid", voltage_level_kv=normalize_voltage_to_kv(v_v, "V"), bus_id="B1")],
        loads=[Load(id="L1", name="Load", voltage_level_kv=normalize_voltage_to_kv(v_v, "V"), bus_id="B1", p_mw=normalize_power_to_mw(p_kw, "kW"))],
    )
    net2 = ElectricalNetwork.import_json(net1.export_json())
    # Mutate purely visual coordinates -> electrical hash MUST remain identical!
    net2.buses[0].display.x = 999.0
    net2.buses[0].display.y = -450.0
    assert net1.compute_model_hash() == net2.compute_model_hash()
