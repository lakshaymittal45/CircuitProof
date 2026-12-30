"""Canonical ElectricalNetwork -> pandapowerNet adapter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List
import pandapower as pp

from app.engineering.canonical_model.model import ElectricalNetwork


@dataclass
class PandapowerMapping:
    net: pp.pandapowerNet
    bus_idx: Dict[str, int] = field(default_factory=dict)
    ext_grid_idx: Dict[str, int] = field(default_factory=dict)
    gen_idx: Dict[str, int] = field(default_factory=dict)
    trafo_idx: Dict[str, int] = field(default_factory=dict)
    line_idx: Dict[str, int] = field(default_factory=dict)
    load_idx: Dict[str, int] = field(default_factory=dict)
    sgen_idx: Dict[str, int] = field(default_factory=dict)
    storage_idx: Dict[str, int] = field(default_factory=dict)
    shunt_idx: Dict[str, int] = field(default_factory=dict)
    assumptions: List[str] = field(default_factory=list)
    unsupported_notes: List[str] = field(default_factory=list)


def build_pandapower_net(network: ElectricalNetwork) -> PandapowerMapping:
    """Convert canonical ElectricalNetwork into a pandapower network with index tracking."""
    net = pp.create_empty_network(
        name=network.name,
        f_hz=network.frequency_hz,
        sn_mva=network.sn_mva_base,
    )
    mapping = PandapowerMapping(net=net)

    # 1. Buses
    for bus in network.buses:
        idx = pp.create_bus(
            net,
            vn_kv=bus.voltage_level_kv,
            name=bus.id,
            in_service=bus.in_service,
            min_vm_pu=bus.v_min_pu,
            max_vm_pu=bus.v_max_pu,
        )
        mapping.bus_idx[bus.id] = idx

    # 2. Grid Sources (External Grids)
    for gs in network.grid_sources:
        b_idx = mapping.bus_idx[gs.bus_id]
        kwargs: Dict = {
            "vm_pu": gs.vm_pu,
            "va_degree": gs.va_degree,
            "name": gs.id,
            "in_service": gs.in_service,
        }
        if gs.s_sc_max_mva is not None:
            kwargs["s_sc_max_mva"] = gs.s_sc_max_mva
            kwargs["rx_max"] = gs.rx_max if gs.rx_max is not None else 0.1
            if gs.rx_max is None:
                mapping.assumptions.append(
                    f"GridSource '{gs.id}' rx_max defaulted to 0.1 for pandapower short-circuit model."
                )
        if gs.s_sc_min_mva is not None:
            kwargs["s_sc_min_mva"] = gs.s_sc_min_mva
            kwargs["rx_min"] = gs.rx_min if gs.rx_min is not None else 0.1
        idx = pp.create_ext_grid(net, bus=b_idx, **kwargs)
        mapping.ext_grid_idx[gs.id] = idx

    # 3. Synchronous / Diesel Generators
    for gen in network.generators:
        b_idx = mapping.bus_idx[gen.bus_id]
        kwargs = {
            "p_mw": gen.p_mw,
            "vm_pu": gen.vm_pu,
            "sn_mva": gen.sn_mva,
            "cos_phi": gen.cos_phi,
            "name": gen.id,
            "slack": gen.slack,
            "in_service": gen.in_service,
        }
        if gen.xd_ss_pu is not None:
            kwargs["xdss_pu"] = gen.xd_ss_pu
        if gen.rd_ss_pu is not None:
            kwargs["rdss_ohm"] = gen.rd_ss_pu * ((gen.voltage_level_kv ** 2) / gen.sn_mva)
        idx = pp.create_gen(net, bus=b_idx, **kwargs)
        mapping.gen_idx[gen.id] = idx

    # 4. Transformers
    for tx in network.transformers:
        hv_idx = mapping.bus_idx[tx.hv_bus_id]
        lv_idx = mapping.bus_idx[tx.lv_bus_id]
        idx = pp.create_transformer_from_parameters(
            net,
            hv_bus=hv_idx,
            lv_bus=lv_idx,
            sn_mva=tx.sn_mva,
            vn_hv_kv=tx.vn_hv_kv,
            vn_lv_kv=tx.vn_lv_kv,
            vkr_percent=tx.vkr_percent,
            vk_percent=tx.vk_percent,
            pfe_kw=tx.pfe_kw,
            i0_percent=tx.i0_percent,
            shift_degree=tx.shift_degree,
            tap_side="hv",
            tap_neutral=0,
            tap_min=tx.tap_min,
            tap_max=tx.tap_max,
            tap_step_percent=tx.tap_step_percent,
            tap_pos=tx.tap_pos,
            max_loading_percent=tx.max_loading_percent,
            name=tx.id,
            in_service=tx.in_service,
        )
        mapping.trafo_idx[tx.id] = idx

    # 5. Cables & Lines
    for branch in [*network.cables, *network.lines]:
        fb_idx = mapping.bus_idx[branch.from_bus_id]
        tb_idx = mapping.bus_idx[branch.to_bus_id]
        idx = pp.create_line_from_parameters(
            net,
            from_bus=fb_idx,
            to_bus=tb_idx,
            length_km=branch.length_km,
            r_ohm_per_km=branch.r_ohm_per_km,
            x_ohm_per_km=branch.x_ohm_per_km,
            c_nf_per_km=branch.c_nf_per_km,
            max_i_ka=branch.max_i_ka,
            parallel=branch.parallel_runs,
            max_loading_percent=branch.max_loading_percent,
            name=branch.id,
            in_service=branch.in_service,
        )
        mapping.line_idx[branch.id] = idx

    # 6. Loads
    for ld in network.loads:
        b_idx = mapping.bus_idx[ld.bus_id]
        eff_p = ld.p_mw * ld.demand_factor
        eff_q = ld.q_mvar * ld.demand_factor
        idx = pp.create_load(
            net,
            bus=b_idx,
            p_mw=eff_p,
            q_mvar=eff_q,
            name=ld.id,
            in_service=ld.in_service,
        )
        mapping.load_idx[ld.id] = idx

    # 7. Static Generators (Solar PV)
    for sg in network.static_generators:
        b_idx = mapping.bus_idx[sg.bus_id]
        kwargs = {
            "p_mw": sg.p_mw,
            "q_mvar": sg.q_mvar,
            "sn_mva": sg.sn_mva,
            "name": sg.id,
            "in_service": sg.in_service,
        }
        if sg.k_short_circuit is not None:
            kwargs["k"] = sg.k_short_circuit
        idx = pp.create_sgen(net, bus=b_idx, **kwargs)
        mapping.sgen_idx[sg.id] = idx

    # 8. Battery Storage
    for bess in network.battery_storages:
        b_idx = mapping.bus_idx[bess.bus_id]
        # pandapower create_storage uses positive p_mw for charging (load sign convention),
        # whereas canonical BatteryStorage uses positive = discharging.
        idx = pp.create_storage(
            net,
            bus=b_idx,
            p_mw=-bess.p_mw,
            max_e_mwh=bess.max_e_mwh,
            sn_mva=bess.sn_mva,
            soc_percent=bess.soc_percent,
            min_e_mwh=0.0,
            max_p_mw=bess.max_p_mw,
            min_p_mw=bess.min_p_mw,
            name=bess.id,
            in_service=bess.in_service,
        )
        mapping.storage_idx[bess.id] = idx

    # 9. Shunt Capacitors (active steps scaled)
    for cap in network.shunt_capacitors:
        b_idx = mapping.bus_idx[cap.bus_id]
        fraction = cap.step_active / cap.steps if cap.steps > 0 else 1.0
        # In pandapower shunt, negative q_mvar injects reactive power (capacitive).
        idx = pp.create_shunt(
            net,
            bus=b_idx,
            q_mvar=-(cap.q_mvar * fraction),
            p_mw=cap.p_mw * fraction,
            vn_kv=cap.voltage_level_kv,
            name=cap.id,
            in_service=cap.in_service and cap.step_active > 0,
        )
        mapping.shunt_idx[cap.id] = idx

    # 10. Switches
    for sw in network.switches:
        if not sw.in_service:
            continue
        b_idx = mapping.bus_idx.get(sw.bus_id)
        if b_idx is None:
            continue
        if sw.element_type == "bus" and sw.element_id in mapping.bus_idx:
            pp.create_switch(
                net, bus=b_idx, element=mapping.bus_idx[sw.element_id],
                et="b", closed=sw.closed, name=sw.id,
            )
        elif sw.element_type in ("line", "cable") and sw.element_id in mapping.line_idx:
            pp.create_switch(
                net, bus=b_idx, element=mapping.line_idx[sw.element_id],
                et="l", closed=sw.closed, name=sw.id,
            )
        elif sw.element_type == "transformer" and sw.element_id in mapping.trafo_idx:
            pp.create_switch(
                net, bus=b_idx, element=mapping.trafo_idx[sw.element_id],
                et="t", closed=sw.closed, name=sw.id,
            )

    # Preserve the actual terminal (including secondary-side breakers).
    for cb in network.circuit_breakers:
        if not cb.in_service:
            continue
        element = cb.protected_element_id
        if element in mapping.line_idx:
            et, index = "l", mapping.line_idx[element]
        elif element in mapping.trafo_idx:
            et, index = "t", mapping.trafo_idx[element]
        else:
            mapping.unsupported_notes.append(f"{cb.id}: breaker on {element} not represented.")
            continue
        pp.create_switch(
            net, bus=mapping.bus_idx[cb.bus_id], element=index, et=et,
            closed=cb.closed, type="CB", name=cb.id,
        )

    mapping.assumptions.append(
        "Balanced 3-phase positive-sequence AC power flow representation (pandapower)."
    )
    return mapping
