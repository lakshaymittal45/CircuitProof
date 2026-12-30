"""Unit & engineering reference tests for CircuitProof core engines."""

from copy import deepcopy
import math
import pytest

from app.engineering.cable_analysis.analyzer import calculate_capacitor_compensation
from app.engineering.canonical_model.model import (
    Bus,
    Cable,
    CircuitBreaker,
    ElectricalNetwork,
    GridSource,
    Load,
    ProtectionRelay,
    Transformer,
)
from app.engineering.load_flow.solver import run_load_flow
from app.engineering.network_validation.validator import validate_network
from app.engineering.protection.coordinator import analyze_protection_coordination, compute_idmt_trip_time_s
from app.engineering.requirements.spec import QuantityWithUnit, RawRequirementInput, compile_requirements
from app.engineering.requirements.unit_normalizer import normalize_quantity
from app.engineering.short_circuit.calculator import run_short_circuit
from app.engineering.transformer_analysis.analyzer import analyze_transformers


def _sample_industrial_network(tx_mva: float = 2.5, with_sc_data: bool = True) -> ElectricalNetwork:
    return ElectricalNetwork(
        network_id="TEST_IND_1",
        name="Test Industrial Plant",
        frequency_hz=50.0,
        buses=[
            Bus(id="BUS_MV", name="11 kV Incomer", voltage_level_kv=11.0, bus_type="slack"),
            Bus(id="BUS_LV_MAIN", name="415 V Main SWB", voltage_level_kv=0.415),
            Bus(id="BUS_LV_LOAD", name="415 V Process Panel", voltage_level_kv=0.415),
        ],
        grid_sources=[
            GridSource(
                id="GRID_1",
                name="Utility 11 kV",
                voltage_level_kv=11.0,
                bus_id="BUS_MV",
                vm_pu=1.0,
                s_sc_max_mva=250.0 if with_sc_data else None,
                s_sc_min_mva=180.0 if with_sc_data else None,
                rx_max=0.1 if with_sc_data else None,
            )
        ],
        transformers=[
            Transformer(
                id="TX_1",
                name="Main TX",
                voltage_level_kv=11.0,
                hv_bus_id="BUS_MV",
                lv_bus_id="BUS_LV_MAIN",
                sn_mva=tx_mva,
                vn_hv_kv=11.0,
                vn_lv_kv=0.415,
                vk_percent=6.0,
                vkr_percent=0.85,
                pfe_kw=2.5,
                max_loading_percent=80.0,
            )
        ],
        cables=[
            Cable(
                id="CBL_1",
                name="Main Feeder",
                voltage_level_kv=0.415,
                from_bus_id="BUS_LV_MAIN",
                to_bus_id="BUS_LV_LOAD",
                length_km=0.08,
                r_ohm_per_km=0.079,
                x_ohm_per_km=0.070,
                max_i_ka=0.50,
                parallel_runs=6,
                installation_method="cable_tray_perforated",
                max_loading_percent=80.0,
            )
        ],
        loads=[
            Load(
                id="LD_1",
                name="Plant Load",
                voltage_level_kv=0.415,
                bus_id="BUS_LV_LOAD",
                p_mw=1.5,
                q_mvar=0.8,
                power_factor=0.88,
                is_critical=True,
            )
        ],
        circuit_breakers=[
            CircuitBreaker(
                id="CB_LV_1",
                name="LV Incomer ACB",
                voltage_level_kv=0.415,
                bus_id="BUS_LV_MAIN",
                protected_element_id="TX_1",
                rated_current_a=4000.0,
                breaking_capacity_ka=65.0,
            ),
            CircuitBreaker(
                id="CB_FDR_1",
                name="Feeder MCCB",
                voltage_level_kv=0.415,
                bus_id="BUS_LV_MAIN",
                protected_element_id="CBL_1",
                rated_current_a=2500.0,
                breaking_capacity_ka=50.0,
            ),
        ],
        protection_relays=[
            ProtectionRelay(
                id="REL_LV_IN",
                name="LV Incomer Relay",
                voltage_level_kv=0.415,
                breaker_id="CB_LV_1",
                protected_element_id="TX_1",
                curve_type="IEC_SI",
                pickup_current_a=3500.0,
                tms=0.25,
            ),
            ProtectionRelay(
                id="REL_FDR_1",
                name="Feeder Relay",
                voltage_level_kv=0.415,
                breaker_id="CB_FDR_1",
                protected_element_id="CBL_1",
                upstream_relay_id="REL_LV_IN",
                curve_type="IEC_SI",
                pickup_current_a=2000.0,
                tms=0.06,
            ),
        ],
    )


def test_unit_normalizer():
    val, unit = normalize_quantity(2000, "kW", "active_power")
    assert math.isclose(val, 2.0) and unit == "MW"
    v_kv, vu = normalize_quantity(415, "V", "voltage")
    assert math.isclose(v_kv, 0.415) and vu == "kV"
    with pytest.raises(ValueError):
        normalize_quantity(10, "bogus", "active_power")


def test_requirements_compiler_tracks_missing_and_assumptions():
    raw = RawRequirementInput(
        project_name="Demo Plant",
        max_demand=QuantityWithUnit(value=2.0, unit="MW"),
        lv_voltage=QuantityWithUnit(value=415, unit="V"),
        apply_explicit_assumptions=True,
    )
    spec = compile_requirements(raw)
    assert spec.max_demand_kw == 2000.0
    assert spec.lv_voltage_kv == 0.415
    assert "utility_sc_mva" in spec.missing_parameters
    assert len(spec.explicit_assumptions) >= 3


def test_network_validation_rejects_disconnected_load():
    net = _sample_industrial_network()
    net.buses.append(Bus(id="BUS_ISOLATED", name="Isolated", voltage_level_kv=0.415))
    net.loads.append(Load(id="LD_ISO", name="Iso Load", voltage_level_kv=0.415, bus_id="BUS_ISOLATED", p_mw=0.1))
    res = validate_network(net)
    assert not res.is_valid
    assert "LD_ISO" in res.unenergized_load_ids


def test_load_flow_monotonicity_and_power_balance():
    net1 = _sample_industrial_network(tx_mva=2.5)
    lf1 = run_load_flow(net1)
    assert lf1.converged
    assert lf1.power_balance is not None and lf1.power_balance.balanced

    net2 = deepcopy(net1)
    net2.loads[0].p_mw = 2.2
    lf2 = run_load_flow(net2)
    assert lf2.converged
    assert lf2.transformer_loadings[0].loading_percent > lf1.transformer_loadings[0].loading_percent
    assert lf2.power_balance.total_losses_mw > lf1.power_balance.total_losses_mw


def test_undersized_transformer_detected():
    net = _sample_industrial_network(tx_mva=1.25)
    lf = run_load_flow(net)
    assert lf.converged
    assert len(lf.overloaded_transformers) == 1
    assert lf.transformer_loadings[0].loading_percent > 80.0


def test_short_circuit_missing_data_returns_insufficient_not_pass():
    net = _sample_industrial_network(with_sc_data=False)
    sc = run_short_circuit(net)
    assert sc.status == "insufficient_data"
    assert len(sc.missing_inputs) >= 1


def test_short_circuit_and_protection_coordination():
    net = _sample_industrial_network(with_sc_data=True)
    sc = run_short_circuit(net)
    assert sc.status == "completed"
    lv_fault = next(b for b in sc.bus_faults if b.bus_id == "BUS_LV_MAIN")
    assert lv_fault.ikss_max_ka is not None and lv_fault.ikss_max_ka > 10.0

    # Verify IDMT formula & CTI
    t = compute_idmt_trip_time_s(20000.0, 2000.0, 0.1, "IEC_SI")
    assert t is not None and t > 0.1
    prot = analyze_protection_coordination(net, sc, cti_required_s=0.30)
    assert prot.overall_status == "PASS"


def test_capacitor_compensation_formula():
    res = calculate_capacitor_compensation(active_power_kw=1000.0, initial_pf=0.80, target_pf=0.95)
    expected = 1000.0 * (math.tan(math.acos(0.80)) - math.tan(math.acos(0.95)))
    assert abs(res.required_qc_kvar - expected) < 0.01


def test_parallel_transformer_compatibility():
    net = _sample_industrial_network()
    tx2 = deepcopy(net.transformers[0])
    tx2.id = "TX_2"
    tx2.vector_group = "Yy0"  # Incompatible with Dyn11!
    net.transformers.append(tx2)
    lf = run_load_flow(net)
    rep = analyze_transformers(net, lf)
    assert not rep.all_parallel_compatible


def test_breaker_positions_reach_ac_model():
    from app.engineering.load_flow.pandapower_adapter import build_pandapower_net

    network = _sample_industrial_network()
    network.circuit_breakers[1].closed = False
    mapping = build_pandapower_net(network)
    devices = mapping.net.switch.set_index("name")
    assert devices.at["CB_LV_1", "et"] == "t"
    assert devices.at["CB_LV_1", "bus"] == mapping.bus_idx["BUS_LV_MAIN"]
    assert not devices.at["CB_FDR_1", "closed"]
    assert devices.at["CB_FDR_1", "et"] == "l"
    assert run_load_flow(network).status == "invalid_topology"
    network.cables.append(network.cables[0].model_copy(update={"id": "CBL_PARALLEL"}))
    assert validate_network(network).is_valid
    network.circuit_breakers[1].bus_id = "BUS_MV"
    assert any(e.code == "INVALID_DEVICE_TERMINAL" for e in validate_network(network).errors)


def test_capacitive_import_balances_without_more_compensation():
    from app.engineering.canonical_model.model import ShuntCapacitor
    from app.engineering.cable_analysis.analyzer import analyze_cables

    network = _sample_industrial_network()
    network.shunt_capacitors.append(ShuntCapacitor(
        id="CAP", name="Bank", voltage_level_kv=0.415,
        bus_id="BUS_LV_MAIN", q_mvar=1.5,
    ))
    result = run_load_flow(network)
    assert result.converged and result.power_balance.balanced
    assert result.power_balance.total_grid_import_mvar < 0
    assert analyze_cables(network, result).compensation is None
