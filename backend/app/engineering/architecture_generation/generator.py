"""Deterministic Electrical Architecture Generation Engine.

Generates multiple candidate three-phase industrial distribution architectures
from a validated EngineeringSpecification using deterministic topology templates
and the illustrative equipment catalog (never using an LLM to invent raw graphs).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.engineering.canonical_model.catalog import (
    EquipmentCatalogEntry,
    get_catalog_by_category,
)
from app.engineering.canonical_model.model import (
    BatteryStorage,
    Bus,
    Cable,
    CircuitBreaker,
    DisplayMetadata,
    ElectricalNetwork,
    Generator,
    GridSource,
    Load,
    NetworkConnection,
    ParameterSource,
    ProtectionRelay,
    ShuntCapacitor,
    StaticGenerator,
    Switch,
    Transformer,
)
from app.engineering.network_validation.validator import NetworkValidationResult, validate_network
from app.engineering.requirements.spec import EngineeringSpecification


SUPPORTED_TOPOLOGIES = [
    "radial",
    "single_bus",
    "dual_transformer",
    "main_tie_main",
    "double_bus",
    "generator_backed",
    "grid_plus_pv",
    "battery_supported",
    "wind_farm", "hybrid_microgrid", "split_bus", "triple_parallel",
]


class GeneratedArchitecture(BaseModel):
    architecture_id: str
    name: str
    topology_type: str
    network: ElectricalNetwork
    validation: NetworkValidationResult
    estimated_capex_usd: float
    equipment_inventory: List[Dict[str, object]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    feasibility_status: str  # "topologically_valid" | "rejected"
    rejection_reason: Optional[str] = None


def _select_transformer(required_kva: float, mv_kv: float, lv_kv: float, tx_z_pct: Optional[float]) -> Tuple[EquipmentCatalogEntry, Dict[str, object]]:
    tx_catalog = sorted(get_catalog_by_category("transformer"), key=lambda x: x.rated_capacity)
    chosen = tx_catalog[-1]
    for item in tx_catalog:
        if item.rated_capacity >= required_kva:
            chosen = item
            break
    specs = dict(chosen.specifications)
    specs["vn_hv_kv"] = mv_kv
    specs["vn_lv_kv"] = lv_kv
    if tx_z_pct is not None:
        specs["vk_percent"] = tx_z_pct
    return chosen, specs


def _select_cable(required_amp_a: float, voltage_kv: float, derating: float) -> Tuple[EquipmentCatalogEntry, int]:
    cables = [c for c in get_catalog_by_category("cable") if abs(c.voltage_rating_kv - voltage_kv) < 0.5]
    if not cables:
        cables = [c for c in get_catalog_by_category("cable") if c.voltage_rating_kv < 1.0]
    cables = sorted(cables, key=lambda x: x.rated_capacity)
    for c in cables:
        if c.rated_capacity * derating >= required_amp_a:
            return c, 1
    largest = cables[-1]
    runs = max(1, math.ceil(required_amp_a / (largest.rated_capacity * derating)))
    return largest, runs


def _select_breaker(required_amp_a: float, voltage_kv: float, est_fault_ka: float = 0.0) -> EquipmentCatalogEntry:
    breakers = [b for b in get_catalog_by_category("breaker") if abs(b.voltage_rating_kv - voltage_kv) < 0.5]
    if not breakers:
        breakers = sorted(get_catalog_by_category("breaker"), key=lambda x: x.rated_capacity)
    breakers = sorted(
        breakers,
        key=lambda x: (float(x.specifications["breaking_capacity_ka"]), x.rated_capacity),
    )
    if voltage_kv < 1.0:
        heavy_duty = [b for b in breakers if float(b.specifications["breaking_capacity_ka"]) >= 120.0]
        if heavy_duty:
            heavy_duty = sorted(heavy_duty, key=lambda x: x.rated_capacity)
            for candidate in heavy_duty:
                if candidate.rated_capacity >= required_amp_a:
                    return candidate
            return heavy_duty[-1]
    if voltage_kv < 1.0 and est_fault_ka >= 80.0:
        heavy_duty = [b for b in breakers if float(b.specifications["breaking_capacity_ka"]) >= 120.0]
        if heavy_duty:
            heavy_duty = sorted(heavy_duty, key=lambda x: x.rated_capacity)
            for candidate in heavy_duty:
                if candidate.rated_capacity >= required_amp_a:
                    return candidate
            return heavy_duty[-1]
    for b in breakers:
        if b.rated_capacity >= required_amp_a and float(b.specifications["breaking_capacity_ka"]) >= est_fault_ka:
            return b
    if voltage_kv < 1.0 and est_fault_ka > 100.0:
        heavy_duty = [b for b in breakers if float(b.specifications["breaking_capacity_ka"]) >= 120.0]
        if heavy_duty:
            heavy_duty = sorted(heavy_duty, key=lambda x: x.rated_capacity)
            for candidate in heavy_duty:
                if candidate.rated_capacity >= required_amp_a:
                    return candidate
            return heavy_duty[-1]
    return breakers[-1]


def _select_generator(required_kva: float) -> EquipmentCatalogEntry:
    gens = sorted(get_catalog_by_category("generator"), key=lambda x: x.rated_capacity)
    for g in gens:
        if g.rated_capacity >= required_kva:
            return g
    return gens[-1]


def _compute_load_split(spec: EngineeringSpecification) -> Tuple[float, float, float, float]:
    """Return (p_crit_mw, q_crit_mvar, p_noncrit_mw, q_noncrit_mvar)."""
    total_mw = (spec.max_demand_kw / 1000.0) * (1.0 + spec.load_growth_percent / 100.0)
    pf = spec.load_power_factor
    tan_phi = math.tan(math.acos(pf))
    crit_frac = spec.critical_load_percent / 100.0
    p_crit = round(total_mw * crit_frac, 4)
    p_noncrit = round(total_mw * (1.0 - crit_frac), 4)
    q_crit = round(p_crit * tan_phi, 4)
    q_noncrit = round(p_noncrit * tan_phi, 4)
    return p_crit, q_crit, p_noncrit, q_noncrit


def _build_single_architecture(
    spec: EngineeringSpecification,
    topology_type: str,
    arch_index: int,
) -> GeneratedArchitecture:
    mv_kv = spec.mv_voltage_kv or 11.0
    lv_kv = spec.lv_voltage_kv
    p_crit, q_crit, p_noncrit, q_noncrit = _compute_load_split(spec)
    total_p_mw = p_crit + p_noncrit
    total_kva = (total_p_mw * 1000.0) / max(spec.load_power_factor, 0.5)
    max_tx_load_frac = spec.constraints.max_transformer_loading_percent / 100.0
    feeder_len_km = (spec.feeders.default_feeder_length_m or 120.0) / 1000.0
    derating = spec.feeders.derating_factor
    sc_mva = spec.sources.utility_sc_mva or 250.0
    rx_ratio = spec.sources.utility_rx_ratio or 0.1

    assumptions: List[str] = list(spec.explicit_assumptions)
    if spec.sources.utility_sc_mva is None:
        assumptions.append(
            "ASSUMPTION: Utility PCC short-circuit level defaulted to 250 MVA (R/X=0.1) in candidate template; verify with utility data."
        )

    limitations: List[str] = [
        "Preliminary deterministic synthesis using illustrative equipment catalog entries.",
        "Balanced three-phase steady-state sizing; harmonic and transient motor-start studies excluded.",
    ]

    buses: List[Bus] = []
    grid_sources: List[GridSource] = []
    generators: List[Generator] = []
    transformers: List[Transformer] = []
    cables: List[Cable] = []
    loads: List[Load] = []
    static_generators: List[StaticGenerator] = []
    battery_storages: List[BatteryStorage] = []
    shunt_capacitors: List[ShuntCapacitor] = []
    switches: List[Switch] = []
    breakers: List[CircuitBreaker] = []
    relays: List[ProtectionRelay] = []
    connections: List[NetworkConnection] = []
    inventory: List[Dict[str, object]] = []
    capex = 0.0

    vmin = spec.constraints.v_min_pu
    vmax = spec.constraints.v_max_pu

    # MV Incoming Bus
    buses.append(Bus(
        id="BUS_MV_IN",
        name=f"MV Main Incomer ({mv_kv} kV)",
        voltage_level_kv=mv_kv,
        bus_type="slack",
        v_min_pu=vmin,
        v_max_pu=vmax,
        display=DisplayMetadata(x=400, y=40),
    ))
    grid_sources.append(GridSource(
        id="GRID_UTILITY",
        name="Utility Grid Supply",
        voltage_level_kv=mv_kv,
        bus_id="BUS_MV_IN",
        vm_pu=1.0,
        s_sc_max_mva=sc_mva,
        s_sc_min_mva=round(sc_mva * 0.7, 2),
        rx_max=rx_ratio,
        rx_min=rx_ratio,
        parameter_source=ParameterSource.USER if spec.sources.utility_sc_mva else ParameterSource.ASSUMPTION,
        display=DisplayMetadata(x=400, y=-70),
    ))

    is_dual_tx = topology_type in ("triple_parallel", "split_bus", "dual_transformer", "main_tie_main", "double_bus") or (
        spec.transformers.transformer_count is not None and spec.transformers.transformer_count >= 2
        and topology_type not in ("radial", "single_bus")
    )
    if topology_type in ("generator_backed", "grid_plus_pv", "battery_supported", "wind_farm", "hybrid_microgrid") and spec.reliability.n_minus_1_required:
        is_dual_tx = True

    # Sizing transformers: for N-1 dual transformer, each transformer must handle 100% of total demand (or critical demand)
    if is_dual_tx:
        req_tx_kva = (total_kva / max_tx_load_frac) if spec.reliability.n_minus_1_required else ((total_kva / 2.0) / max_tx_load_frac)
    else:
        req_tx_kva = total_kva / max_tx_load_frac

    if topology_type == "triple_parallel":
        req_tx_kva = total_kva / max_tx_load_frac / (2 if spec.reliability.n_minus_1_required else 3)
    elif topology_type == "split_bus":
        req_tx_kva = max(math.hypot(p_crit, q_crit), math.hypot(p_noncrit, q_noncrit)) * 1000 / max_tx_load_frac
    tx_entry, tx_specs = _select_transformer(spec.transformers.selected_kva or req_tx_kva, mv_kv, lv_kv, spec.transformers.impedance_percent)
    if tx_entry.rated_capacity < req_tx_kva:
        limitations.append(f"Selected transformer below sizing target of {req_tx_kva:.0f} kVA. Review loading.")
    est_mv_ik_ka = sc_mva / (math.sqrt(3) * mv_kv)
    mv_cb_entry = _select_breaker((total_kva / (math.sqrt(3) * mv_kv)), mv_kv, est_fault_ka=est_mv_ik_ka * 1.1)

    # Approximate LV bus fault current (per parallel transformer when bus tie closed)
    n_parallel_lv_tx = 3 if topology_type == "triple_parallel" else 2 if is_dual_tx and topology_type != "split_bus" else 1
    est_lv_ik_ka = n_parallel_lv_tx * ((float(tx_specs["sn_mva"]) * 1000.0) / (math.sqrt(3) * lv_kv * (float(tx_specs["vk_percent"]) / 100.0))) / 1000.0

    # Helper to add transformer + MV/LV breakers
    def _add_tx(tx_id: str, hv_bus: str, lv_bus: str, x_pos: float):
        nonlocal capex
        transformers.append(Transformer(
            id=tx_id,
            name=f"{tx_id} ({tx_entry.rated_capacity:.0f} kVA)",
            voltage_level_kv=mv_kv,
            hv_bus_id=hv_bus,
            lv_bus_id=lv_bus,
            sn_mva=float(tx_specs["sn_mva"]),
            vn_hv_kv=float(tx_specs["vn_hv_kv"]),
            vn_lv_kv=float(tx_specs["vn_lv_kv"]),
            vk_percent=float(tx_specs["vk_percent"]),
            vkr_percent=float(tx_specs["vkr_percent"]),
            pfe_kw=float(tx_specs["pfe_kw"]),
            i0_percent=float(tx_specs["i0_percent"]),
            vector_group=spec.transformers.vector_group,
            shift_degree={"Dyn11": -30.0, "Dyn1": 30.0, "Yyn0": 0.0}.get(spec.transformers.vector_group, 0.0),
            cooling_type=str(tx_specs.get("cooling_type", "ONAN")),
            max_loading_percent=spec.constraints.max_transformer_loading_percent,
            catalog_code=tx_entry.catalog_code,
            parameter_source=ParameterSource.CATALOG,
            unit_cost_usd=tx_entry.unit_cost_usd,
            display=DisplayMetadata(x=x_pos, y=180),
        ))
        capex += tx_entry.unit_cost_usd
        inventory.append({"id": tx_id, "category": "transformer", "catalog": tx_entry.catalog_code, "cost_usd": tx_entry.unit_cost_usd})

        # MV Breaker + Relay
        mv_cb_id = f"CB_MV_{tx_id}"
        breakers.append(CircuitBreaker(
            id=mv_cb_id,
            name=f"MV VCB {tx_id}",
            voltage_level_kv=mv_kv,
            bus_id=hv_bus,
            protected_element_id=tx_id,
            rated_current_a=float(mv_cb_entry.specifications["rated_current_a"]),
            breaking_capacity_ka=float(mv_cb_entry.specifications["breaking_capacity_ka"]),
            catalog_code=mv_cb_entry.catalog_code,
            unit_cost_usd=mv_cb_entry.unit_cost_usd,
        ))
        capex += mv_cb_entry.unit_cost_usd
        relays.append(ProtectionRelay(
            id=f"REL_MV_{tx_id}",
            name=f"MV Overcurrent Relay {tx_id}",
            voltage_level_kv=mv_kv,
            breaker_id=mv_cb_id,
            protected_element_id=tx_id,
            curve_type="IEC_SI",
            pickup_current_a=round((float(tx_specs["sn_mva"]) * 1000.0) / (math.sqrt(3) * mv_kv) * 1.15, 1),
            tms=0.40,
        ))

        # LV Incomer Breaker
        lv_i_rated = (float(tx_specs["sn_mva"]) * 1000.0) / (math.sqrt(3) * lv_kv)
        lv_cb_entry = _select_breaker(lv_i_rated * 1.05, lv_kv, est_fault_ka=est_lv_ik_ka * 1.05)
        lv_cb_id = f"CB_LV_{tx_id}"
        breakers.append(CircuitBreaker(
            id=lv_cb_id,
            name=f"LV ACB {tx_id}",
            voltage_level_kv=lv_kv,
            bus_id=lv_bus,
            protected_element_id=tx_id,
            rated_current_a=float(lv_cb_entry.specifications["rated_current_a"]),
            breaking_capacity_ka=float(lv_cb_entry.specifications["breaking_capacity_ka"]),
            catalog_code=lv_cb_entry.catalog_code,
            unit_cost_usd=lv_cb_entry.unit_cost_usd,
        ))
        capex += lv_cb_entry.unit_cost_usd
        relays.append(ProtectionRelay(
            id=f"REL_LV_{tx_id}",
            name=f"LV Incomer Relay {tx_id}",
            voltage_level_kv=lv_kv,
            breaker_id=lv_cb_id,
            protected_element_id=tx_id,
            upstream_relay_id=f"REL_MV_{tx_id}",
            curve_type="IEC_SI",
            pickup_current_a=round(lv_i_rated * 1.05, 1),
                tms=0.22,
        ))

    # Build topology-specific bus & transformer arrangements
    lv_bus_crit = "BUS_LV_MAIN"
    lv_bus_noncrit = "BUS_LV_MAIN"

    if not is_dual_tx:
        buses.append(Bus(
            id="BUS_LV_MAIN",
            name=f"LV Main Switchboard ({lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            is_critical_bus=True,
            display=DisplayMetadata(x=400, y=310),
        ))
        _add_tx("TX_1", "BUS_MV_IN", "BUS_LV_MAIN", 400)
    elif topology_type not in ("main_tie_main", "double_bus", "split_bus"):
        buses.append(Bus(
            id="BUS_LV_MAIN",
            name=f"LV Main Switchboard ({lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            is_critical_bus=True,
            display=DisplayMetadata(x=400, y=310),
        ))
        _add_tx("TX_1", "BUS_MV_IN", "BUS_LV_MAIN", 280)
        _add_tx("TX_2", "BUS_MV_IN", "BUS_LV_MAIN", 520)
        if topology_type == "triple_parallel":
            _add_tx("TX_3", "BUS_MV_IN", "BUS_LV_MAIN", 760)
    elif topology_type in ("main_tie_main", "split_bus"):
        buses.append(Bus(
            id="BUS_LV_A",
            name=f"LV Bus Section A (Critical, {lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            is_critical_bus=True,
            display=DisplayMetadata(x=240, y=310),
        ))
        buses.append(Bus(
            id="BUS_LV_B",
            name=f"LV Bus Section B ({lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            display=DisplayMetadata(x=560, y=310),
        ))
        _add_tx("TX_1", "BUS_MV_IN", "BUS_LV_A", 240)
        _add_tx("TX_2", "BUS_MV_IN", "BUS_LV_B", 560)
        switches.append(Switch(
            id="SW_TIE_LV",
            name="LV Bus-Tie Breaker",
            voltage_level_kv=lv_kv,
            bus_id="BUS_LV_A",
            element_id="BUS_LV_B",
            element_type="bus",
            closed=topology_type != "split_bus",
            switch_type="TIE",
        ))
        lv_bus_crit = "BUS_LV_A"
        lv_bus_noncrit = "BUS_LV_B"
    elif topology_type == "double_bus":
        buses.append(Bus(
            id="BUS_MV_2",
            name=f"MV Reserve Bus ({mv_kv} kV)",
            voltage_level_kv=mv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            display=DisplayMetadata(x=600, y=40),
        ))
        switches.append(Switch(
            id="SW_TIE_MV",
            name="MV Bus Coupler",
            voltage_level_kv=mv_kv,
            bus_id="BUS_MV_IN",
            element_id="BUS_MV_2",
            element_type="bus",
            closed=topology_type != "split_bus",
            switch_type="TIE",
        ))
        buses.append(Bus(
            id="BUS_LV_A",
            name=f"LV Bus A (Critical, {lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            is_critical_bus=True,
            display=DisplayMetadata(x=240, y=310),
        ))
        buses.append(Bus(
            id="BUS_LV_B",
            name=f"LV Bus B ({lv_kv*1000:.0f} V)",
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            display=DisplayMetadata(x=560, y=310),
        ))
        _add_tx("TX_1", "BUS_MV_IN", "BUS_LV_A", 240)
        _add_tx("TX_2", "BUS_MV_2", "BUS_LV_B", 560)
        switches.append(Switch(
            id="SW_TIE_LV",
            name="LV Bus Coupler",
            voltage_level_kv=lv_kv,
            bus_id="BUS_LV_A",
            element_id="BUS_LV_B",
            element_type="bus",
            closed=topology_type != "split_bus",
            switch_type="TIE",
        ))
        lv_bus_crit = "BUS_LV_A"
        lv_bus_noncrit = "BUS_LV_B"

    # Feeder Buses & Cables for Critical and Non-Critical Loads
    def _add_feeder_and_load(
        bus_id: str,
        bus_name: str,
        parent_bus: str,
        cable_id: str,
        load_id: str,
        load_name: str,
        p_mw: float,
        q_mvar: float,
        is_critical: bool,
        x_pos: float,
    ):
        nonlocal capex
        if p_mw <= 0:
            return
        buses.append(Bus(
            id=bus_id,
            name=bus_name,
            voltage_level_kv=lv_kv,
            v_min_pu=vmin,
            v_max_pu=vmax,
            is_critical_bus=is_critical,
            display=DisplayMetadata(x=x_pos, y=460),
        ))
        s_kva = math.hypot(p_mw, q_mvar) * 1000.0
        # Include 0.94 worst-case voltage factor so LV cable loading remains below max_loading even at 0.95 pu
        i_load_a = s_kva / (math.sqrt(3) * lv_kv * 0.94)
        required_i_a = i_load_a / (spec.constraints.max_cable_loading_percent / 100.0)
        c_entry, runs = _select_cable(required_i_a, lv_kv, derating)
        if is_critical and spec.reliability.n_minus_1_required and topology_type != "radial":
            # Ensure at least N+1 parallel runs on critical feeder so losing 1 run preserves thermal margin
            runs = max(2, runs + 1 if runs == 1 else runs)
            per_run_amp = c_entry.rated_capacity * derating
            while (runs - 1) * per_run_amp < required_i_a:
                runs += 1
        c_specs = c_entry.specifications
        eff_max_i_ka = (float(c_specs["base_ampacity_a"]) * derating) / 1000.0
        cable_cost = c_entry.unit_cost_usd * (feeder_len_km * 1000.0) * runs
        capex += cable_cost
        cables.append(Cable(
            id=cable_id,
            name=f"{cable_id} ({runs}x {c_specs['cross_section_mm2']:.0f}mm² Cu)",
            voltage_level_kv=lv_kv,
            from_bus_id=parent_bus,
            to_bus_id=bus_id,
            length_km=feeder_len_km,
            r_ohm_per_km=float(c_specs["r_ohm_per_km"]),
            x_ohm_per_km=float(c_specs["x_ohm_per_km"]),
            c_nf_per_km=float(c_specs["c_nf_per_km"]),
            max_i_ka=round(eff_max_i_ka, 4),
            cross_section_mm2=float(c_specs["cross_section_mm2"]),
            conductor_material="Cu",
            parallel_runs=runs,
            derating_factor=derating,
            installation_method=spec.feeders.installation_method,
            max_loading_percent=spec.constraints.max_cable_loading_percent,
            short_time_withstand_ka=float(c_specs["short_time_withstand_ka"]),
            catalog_code=c_entry.catalog_code,
            parameter_source=ParameterSource.CATALOG,
            unit_cost_usd=round(cable_cost, 2),
        ))
        inventory.append({
            "id": cable_id, "category": "cable",
            "catalog": f"{runs}x {c_entry.catalog_code}", "cost_usd": round(cable_cost, 2),
        })

        # Feeder MCCB + Relay
        f_cb = _select_breaker(i_load_a * 1.25, lv_kv, est_fault_ka=est_lv_ik_ka)
        f_cb_id = f"CB_{cable_id}"
        breakers.append(CircuitBreaker(
            id=f_cb_id,
            name=f"Feeder Breaker {cable_id}",
            voltage_level_kv=lv_kv,
            bus_id=parent_bus,
            protected_element_id=cable_id,
            rated_current_a=float(f_cb.specifications["rated_current_a"]),
            breaking_capacity_ka=float(f_cb.specifications["breaking_capacity_ka"]),
            catalog_code=f_cb.catalog_code,
            unit_cost_usd=f_cb.unit_cost_usd,
        ))
        capex += f_cb.unit_cost_usd
        relays.append(ProtectionRelay(
            id=f"REL_{cable_id}",
            name=f"Feeder Relay {cable_id}",
            voltage_level_kv=lv_kv,
            breaker_id=f_cb_id,
            protected_element_id=cable_id,
            upstream_relay_id="REL_LV_TX_2" if parent_bus == "BUS_LV_B" else "REL_LV_TX_1",
            curve_type="IEC_SI",
            pickup_current_a=round(i_load_a * 1.15, 1),
            tms=0.02,
        ))

        loads.append(Load(
            id=load_id,
            name=load_name,
            voltage_level_kv=lv_kv,
            bus_id=bus_id,
            p_mw=p_mw,
            q_mvar=q_mvar,
            power_factor=spec.load_power_factor,
            is_critical=is_critical,
            load_group="critical" if is_critical else "non_critical",
            display=DisplayMetadata(x=x_pos, y=580),
        ))

    if p_crit > 0:
        _add_feeder_and_load(
            "BUS_LV_CRIT", "Critical Process Panel", lv_bus_crit,
            "CBL_CRIT", "LOAD_CRITICAL", "Critical Industrial Loads",
            p_crit, q_crit, True, 240,
        )
    if p_noncrit > 0:
        _add_feeder_and_load(
            "BUS_LV_NONCRIT", "General Facility Panel", lv_bus_noncrit,
            "CBL_NONCRIT", "LOAD_NONCRIT", "Non-Critical Industrial Loads",
            p_noncrit, q_noncrit, False, 560,
        )

    # Power factor correction capacitor bank if load PF < target min PF
    # Target slightly above min_power_factor (+0.03) at LV bus so PCC PF remains compliant after transformer Q_loss
    if spec.load_power_factor < spec.constraints.min_power_factor:
        phi1 = math.acos(spec.load_power_factor)
        target_lv_pf = min(0.98, spec.constraints.min_power_factor + 0.035)
        phi2 = math.acos(target_lv_pf)
        req_qc_kvar = total_p_mw * 1000.0 * (math.tan(phi1) - math.tan(phi2))
        cap_entry = sorted(get_catalog_by_category("capacitor"), key=lambda x: x.rated_capacity)[-1]
        for c in sorted(get_catalog_by_category("capacitor"), key=lambda x: x.rated_capacity):
            if c.rated_capacity >= req_qc_kvar * 0.9:
                cap_entry = c
                break
        shunt_capacitors.append(ShuntCapacitor(
            id="CAP_BANK_1",
            name=f"APFC Bank ({cap_entry.rated_capacity:.0f} kvar)",
            voltage_level_kv=lv_kv,
            bus_id=lv_bus_crit,
            q_mvar=round(max(req_qc_kvar, cap_entry.rated_capacity) / 1000.0, 4),
            steps=int(cap_entry.specifications["steps"]),
            step_active=int(cap_entry.specifications["steps"]),
            catalog_code=cap_entry.catalog_code,
            parameter_source=ParameterSource.CALCULATED,
            unit_cost_usd=cap_entry.unit_cost_usd,
        ))
        capex += cap_entry.unit_cost_usd
        inventory.append({"id": "CAP_BANK_1", "category": "capacitor", "catalog": cap_entry.catalog_code, "cost_usd": cap_entry.unit_cost_usd})

    # Backup Diesel Generator (for generator_backed or when required by N-1 / backup requirement)
    if topology_type == "generator_backed" or (
        (spec.sources.backup_generator_required or spec.reliability.n_minus_1_required)
        and topology_type in ("main_tie_main", "dual_transformer", "double_bus", "battery_supported", "wind_farm", "hybrid_microgrid", "split_bus", "triple_parallel")
    ):
        req_gen_kva = spec.sources.generator_rating_kva or ((p_crit * 1000.0) / 0.8 if p_crit > 0 else total_kva)
        gen_entry = _select_generator(req_gen_kva)
        # In normal grid-connected mode, standby generator is modeled as in_service=False unless dispatched,
        # OR for generator_backed peaking/sync mode we can set p_mw=0 or in_service=True if synchronous.
        # Keep backup generator ready (in_service=False in normal grid mode so it doesn't distort normal grid PF,
        # while Contingency Engine activates it on utility outage!).
        generators.append(Generator(
            id="GEN_BACKUP_1",
            name=f"Backup Diesel Gen ({gen_entry.rated_capacity:.0f} kVA)",
            voltage_level_kv=lv_kv,
            bus_id=lv_bus_crit,
            gen_type="diesel",
            p_mw=float(gen_entry.specifications["p_mw"]),
            sn_mva=float(gen_entry.specifications["sn_mva"]),
            cos_phi=float(gen_entry.specifications["cos_phi"]),
            xd_ss_pu=float(gen_entry.specifications["xd_ss_pu"]),
            rd_ss_pu=float(gen_entry.specifications["rd_ss_pu"]),
            is_backup_only=True,
            in_service=False,
            catalog_code=gen_entry.catalog_code,
            parameter_source=ParameterSource.CATALOG,
            unit_cost_usd=gen_entry.unit_cost_usd,
            display=DisplayMetadata(x=80, y=310),
        ))
        capex += gen_entry.unit_cost_usd
        inventory.append({"id": "GEN_BACKUP_1", "category": "generator", "catalog": gen_entry.catalog_code, "cost_usd": gen_entry.unit_cost_usd})
        assumptions.append("Backup diesel generator modeled as standby (off-line during normal grid-parallel operation; dispatched on N-1 source outage).")

    # Solar PV
    if topology_type in ("grid_plus_pv", "battery_supported", "hybrid_microgrid"):
        pv_kw = spec.sources.solar_pv_kw or round(spec.max_demand_kw * 0.25, 1)
        panels = math.ceil(pv_kw * 1000 / spec.sources.panel_watts)
        pv_kw = panels * spec.sources.panel_watts / 1000
        pv_mw = pv_kw / 1000
        pv_cost = pv_kw * 950.0  # Illustrative $950/kWp industrial rooftop PV
        static_generators.append(StaticGenerator(
            id="PV_ARRAY_1",
            name=f"Industrial Solar PV ({pv_kw:.0f} kWp)",
            voltage_level_kv=lv_kv,
            bus_id=lv_bus_crit,
            p_mw=pv_mw,
            q_mvar=0.0,
            sn_mva=round(pv_mw * 1.1, 4),
            source_kind="solar_pv",
            panel_count=panels, panel_watts=spec.sources.panel_watts,
            parameter_source=ParameterSource.ASSUMPTION if spec.sources.solar_pv_kw is None else ParameterSource.USER,
            unit_cost_usd=pv_cost,
            display=DisplayMetadata(x=680, y=310),
        ))
        capex += pv_cost
        inventory.append({"id": "PV_ARRAY_1", "category": "pv", "catalog": f"PV-{pv_kw:.0f}kW", "cost_usd": pv_cost})

    if topology_type in ("wind_farm", "hybrid_microgrid"):
        kw = spec.sources.wind_kw or spec.max_demand_kw * 0.25
        cost = kw * 1550
        static_generators.append(StaticGenerator(
            id="WIND_1", name=f"Wind turbine ({kw:g} kW)", source_kind="wind",
            bus_id=lv_bus_crit, voltage_level_kv=lv_kv, p_mw=kw / 1000,
            sn_mva=kw * 1.1 / 1000, unit_cost_usd=cost,
            parameter_source=ParameterSource.USER if spec.sources.wind_kw else ParameterSource.ASSUMPTION,
        ))
        inventory.append({"id": "WIND_1", "category": "wind", "catalog": f"WT-{kw:g}", "cost_usd": cost})
        capex += cost
        assumptions.append("Grid-following turbine converter at unity PF. Wind cost assumed at 1550 USD/kW.")

    if topology_type in ("battery_supported", "hybrid_microgrid"):
        bess_kw = spec.sources.bess_power_kw or round(spec.max_demand_kw * 0.20, 1)
        bess_kwh = spec.sources.bess_energy_kwh or round(bess_kw * 2.0, 1)
        bess_mw = bess_kw / 1000
        kind = spec.sources.storage_kind
        efficiency, cost_rate = {"lithium_ion": (0.90, 350), "flow_battery": (0.75, 450),
                                 "pumped_hydro": (0.80, 200), "flywheel": (0.85, 900)}[kind]
        bess_cost = bess_kwh * cost_rate
        assumptions.append(f"{kind} equivalent at AC terminals. Illustrative {cost_rate} USD/kWh excluding civil works, {efficiency:.0%} round-trip efficiency.")
        battery_storages.append(BatteryStorage(
            id="BESS_1",
            name=f"{kind.replace('_', ' ').title()} ({bess_kw:g} kW / {bess_kwh:g} kWh)",
            storage_kind=kind, round_trip_efficiency=efficiency, soc_percent=spec.sources.initial_soc,
            head_m=spec.sources.head_m if kind == "pumped_hydro" else None,
            voltage_level_kv=lv_kv,
            bus_id=lv_bus_crit,
            p_mw=min(bess_mw * 0.5, bess_kwh / 1000 * spec.sources.initial_soc / 100 * math.sqrt(efficiency)),  # illustrative peak-shaving discharge
            max_p_mw=bess_mw,
            min_p_mw=-bess_mw,
            max_e_mwh=bess_kwh / 1000,
            sn_mva=bess_mw * 1.1,
            unit_cost_usd=bess_cost,
            display=DisplayMetadata(x=680, y=420),
        ))
        capex += bess_cost
        inventory.append({"id": "BESS_1", "category": kind, "catalog": f"{kind}-{bess_kw:.0f}kW", "cost_usd": bess_cost})

    # Build explicit topological connections list G = (V, E)
    for tx in transformers:
        connections.append(NetworkConnection(id=f"CONN_{tx.id}_HV", from_component_id=tx.hv_bus_id, to_component_id=tx.id, connection_type="transformer"))
        connections.append(NetworkConnection(id=f"CONN_{tx.id}_LV", from_component_id=tx.id, to_component_id=tx.lv_bus_id, connection_type="transformer"))
    for c in cables:
        connections.append(NetworkConnection(id=f"CONN_{c.id}", from_component_id=c.from_bus_id, to_component_id=c.to_bus_id, connection_type="branch"))

    network = ElectricalNetwork(
        network_id=f"NET_{topology_type.upper()}_{arch_index}",
        name=f"{spec.project_name} — {topology_type.replace('_', ' ').title()}",
        frequency_hz=spec.frequency_hz,
        architecture_type=topology_type,
        buses=buses,
        grid_sources=grid_sources,
        generators=generators,
        transformers=transformers,
        cables=cables,
        loads=loads,
        static_generators=static_generators,
        battery_storages=battery_storages,
        shunt_capacitors=shunt_capacitors,
        switches=switches,
        circuit_breakers=breakers,
        protection_relays=relays,
        connections=connections,
        assumptions=assumptions,
    )

    validation = validate_network(network)
    feasibility = "topologically_valid" if validation.is_valid else "rejected"
    rejection = None if validation.is_valid else "; ".join(e.message for e in validation.errors)

    return GeneratedArchitecture(
        architecture_id=f"ARCH_{topology_type.upper()}_{arch_index}",
        name=f"{topology_type.replace('_', ' ').title()} Architecture",
        topology_type=topology_type,
        network=network,
        validation=validation,
        estimated_capex_usd=round(capex, 2),
        equipment_inventory=inventory,
        assumptions=assumptions,
        limitations=limitations,
        feasibility_status=feasibility,
        rejection_reason=rejection,
    )


def generate_candidate_architectures(
    spec: EngineeringSpecification,
    requested_topologies: Optional[List[str]] = None,
) -> List[GeneratedArchitecture]:
    """Generate multiple candidate industrial distribution architectures from specification."""
    if requested_topologies:
        candidates_types = [t for t in requested_topologies if t in SUPPORTED_TOPOLOGIES]
    else:
        permitted = [t for t in spec.constraints.permitted_architectures if t in SUPPORTED_TOPOLOGIES]
        if spec.reliability.n_minus_1_required or (spec.transformers.transformer_count and spec.transformers.transformer_count >= 2):
            # Include dual/redundant options plus radial baseline for transparent comparison
            candidates_types = [
                t for t in ["radial", "dual_transformer", "main_tie_main", "generator_backed", "double_bus", "grid_plus_pv", "battery_supported"]
                if t in permitted
            ]
        else:
            candidates_types = [
                t for t in ["radial", "single_bus", "dual_transformer", "main_tie_main", "generator_backed", "grid_plus_pv"]
                if t in permitted
            ]

    if not candidates_types:
        candidates_types = ["radial", "dual_transformer", "main_tie_main"]

    results: List[GeneratedArchitecture] = []
    for idx, topo in enumerate(candidates_types, start=1):
        results.append(_build_single_architecture(spec, topo, idx))
    return results
