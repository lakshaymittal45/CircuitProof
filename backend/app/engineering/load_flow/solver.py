"""AC Load-Flow Simulation Engine using pandapower."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Literal, Optional
import pandapower as pp
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.pandapower_adapter import build_pandapower_net
from app.engineering.network_validation.validator import validate_network


class BusVoltageResult(BaseModel):
    bus_id: str
    name: str
    vn_kv: float
    vm_pu: float
    va_degree: float
    v_min_pu: float
    v_max_pu: float
    within_limits: bool
    violation_type: Optional[str] = None  # "undervoltage" | "overvoltage" | None


class BranchLoadingResult(BaseModel):
    branch_id: str
    name: str
    from_bus_id: str
    to_bus_id: str
    i_from_ka: float
    i_to_ka: float
    i_ka: float
    max_i_ka: float
    loading_percent: float
    max_allowed_loading_percent: float
    p_from_mw: float
    q_from_mvar: float
    pl_mw: float
    ql_mvar: float
    voltage_drop_percent: float
    overloaded: bool


class TransformerLoadingResult(BaseModel):
    transformer_id: str
    name: str
    hv_bus_id: str
    lv_bus_id: str
    sn_mva: float
    s_actual_mva: float
    i_hv_a: Optional[float] = None
    i_lv_a: Optional[float] = None
    p_hv_mw: float
    q_hv_mvar: float
    p_lv_mw: float
    q_lv_mvar: float
    pl_mw: float
    ql_mvar: float
    loading_percent: float
    max_allowed_loading_percent: float
    overloaded: bool


class PowerBalanceResult(BaseModel):
    total_grid_import_mw: float
    total_grid_import_mvar: float
    total_generation_mw: float
    total_generation_mvar: float
    total_load_mw: float
    total_load_mvar: float
    total_shunt_q_mvar: float
    total_losses_mw: float
    total_losses_mvar: float
    active_power_mismatch_mw: float
    reactive_power_mismatch_mvar: float
    balanced: bool
    tolerance_mw: float = 1e-3
    facility_power_factor: Optional[float] = None


class LoadFlowOutput(BaseModel):
    engine_name: str = "pandapower"
    engine_version: str = pp.__version__
    algorithm: str
    input_model_hash: str
    converged: bool
    status: str  # "converged" | "failed" | "invalid_topology"
    execution_time_ms: float
    error_message: Optional[str] = None
    bus_voltages: List[BusVoltageResult] = Field(default_factory=list)
    branch_loadings: List[BranchLoadingResult] = Field(default_factory=list)
    transformer_loadings: List[TransformerLoadingResult] = Field(default_factory=list)
    power_balance: Optional[PowerBalanceResult] = None
    voltage_violations: List[str] = Field(default_factory=list)
    overloaded_branches: List[str] = Field(default_factory=list)
    overloaded_transformers: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


def run_load_flow(
    network: ElectricalNetwork,
    algorithm: Literal["nr", "bfsw"] = "nr",
    v_min_override_pu: Optional[float] = None,
    v_max_override_pu: Optional[float] = None,
) -> LoadFlowOutput:
    """Execute real AC power-flow calculation on the canonical ElectricalNetwork."""
    t0 = time.perf_counter()
    model_hash = network.compute_model_hash()

    validation = validate_network(network)
    if not validation.is_valid:
        elapsed = (time.perf_counter() - t0) * 1000.0
        err_msgs = "; ".join(e.message for e in validation.errors)
        return LoadFlowOutput(
            algorithm=algorithm,
            input_model_hash=model_hash,
            converged=False,
            status="invalid_topology",
            execution_time_ms=round(elapsed, 3),
            error_message=f"Network validation failed: {err_msgs}",
            limitations=["Cannot solve power flow on topologically invalid or unenergized network."],
        )

    mapping = build_pandapower_net(network)
    net = mapping.net
    limitations = [
        "Assumes balanced three-phase sinusoidal steady-state operation.",
        "Harmonics, transient motor starting, and DC components are excluded.",
    ]
    limitations.extend(mapping.unsupported_notes)

    try:
        pp.runpp(net, algorithm=algorithm, calculate_voltage_angles=True, enforce_q_lims=True)
    except Exception as exc:  # noqa: BLE001
        elapsed = (time.perf_counter() - t0) * 1000.0
        return LoadFlowOutput(
            algorithm=algorithm,
            input_model_hash=model_hash,
            converged=False,
            status="failed",
            execution_time_ms=round(elapsed, 3),
            error_message=f"pandapower solver error: {exc}",
            assumptions=mapping.assumptions,
            limitations=limitations,
        )

    elapsed = (time.perf_counter() - t0) * 1000.0
    converged = bool(getattr(net, "converged", False))
    missing = []
    if converged:
        for devices, indices, results, field in (
            (network.buses, mapping.bus_idx, net.res_bus, "vm_pu"),
            ([*network.cables, *network.lines], mapping.line_idx, net.res_line, "loading_percent"),
            (network.transformers, mapping.trafo_idx, net.res_trafo, "loading_percent"),
        ):
            missing.extend(obj.id for obj in devices
                           if obj.in_service and not math.isfinite(results.at[indices[obj.id], field]))
    if missing or not converged:
        return LoadFlowOutput(
            algorithm=algorithm,
            input_model_hash=model_hash,
            converged=False,
            status="failed",
            execution_time_ms=round(elapsed, 3),
            error_message=(f"Missing in-service measurements for {', '.join(missing)}." if missing else
                           "AC power flow did not converge within solver iteration/tolerance limits."),
            assumptions=mapping.assumptions,
            limitations=limitations,
        )

    bus_voltages: List[BusVoltageResult] = []
    voltage_violations: List[str] = []
    bus_vm_map: Dict[str, float] = {}

    for bus in network.buses:
        idx = mapping.bus_idx[bus.id]
        vm = float(net.res_bus.at[idx, "vm_pu"])
        va = float(net.res_bus.at[idx, "va_degree"])
        if math.isnan(vm):
            vm = 0.0
        if math.isnan(va):
            va = 0.0
        vmin = v_min_override_pu if v_min_override_pu is not None else bus.v_min_pu
        vmax = v_max_override_pu if v_max_override_pu is not None else bus.v_max_pu
        vtype: Optional[str] = None
        if bus.in_service:
            if vm < vmin:
                vtype = "undervoltage"
                voltage_violations.append(f"{bus.id}: {vm:.4f} pu < {vmin:.4f} pu")
            elif vm > vmax:
                vtype = "overvoltage"
                voltage_violations.append(f"{bus.id}: {vm:.4f} pu > {vmax:.4f} pu")
        bus_vm_map[bus.id] = vm
        bus_voltages.append(
            BusVoltageResult(
                bus_id=bus.id,
                name=bus.name,
                vn_kv=bus.voltage_level_kv,
                vm_pu=vm,
                va_degree=round(va, 4),
                v_min_pu=vmin,
                v_max_pu=vmax,
                within_limits=vtype is None,
                violation_type=vtype,
            )
        )

    branch_loadings: List[BranchLoadingResult] = []
    overloaded_branches: List[str] = []
    total_branch_pl_mw = 0.0
    total_branch_ql_mvar = 0.0

    for branch in [*network.cables, *network.lines]:
        idx = mapping.line_idx[branch.id]
        i_from = float(net.res_line.at[idx, "i_from_ka"])
        i_to = float(net.res_line.at[idx, "i_to_ka"])
        i_ka = float(net.res_line.at[idx, "i_ka"])
        loading_pct = float(net.res_line.at[idx, "loading_percent"])
        p_from = float(net.res_line.at[idx, "p_from_mw"])
        q_from = float(net.res_line.at[idx, "q_from_mvar"])
        pl = float(net.res_line.at[idx, "pl_mw"])
        ql = float(net.res_line.at[idx, "ql_mvar"])
        if math.isnan(loading_pct):
            loading_pct = 0.0
        if math.isnan(pl):
            pl = 0.0
        if math.isnan(ql):
            ql = 0.0
        total_branch_pl_mw += pl
        total_branch_ql_mvar += ql

        v_from = bus_vm_map.get(branch.from_bus_id, 1.0)
        v_to = bus_vm_map.get(branch.to_bus_id, 1.0)
        vdrop_pct = abs(v_from - v_to) * 100.0
        is_over = branch.in_service and (loading_pct > branch.max_loading_percent)
        if is_over:
            overloaded_branches.append(f"{branch.id}: {loading_pct:.2f}% > {branch.max_loading_percent:.1f}%")

        branch_loadings.append(
            BranchLoadingResult(
                branch_id=branch.id,
                name=branch.name,
                from_bus_id=branch.from_bus_id,
                to_bus_id=branch.to_bus_id,
                i_from_ka=round(i_from if not math.isnan(i_from) else 0.0, 4),
                i_to_ka=round(i_to if not math.isnan(i_to) else 0.0, 4),
                i_ka=round(i_ka if not math.isnan(i_ka) else 0.0, 4),
                max_i_ka=branch.max_i_ka * branch.parallel_runs,
                loading_percent=loading_pct,
                max_allowed_loading_percent=branch.max_loading_percent,
                p_from_mw=round(p_from if not math.isnan(p_from) else 0.0, 5),
                q_from_mvar=round(q_from if not math.isnan(q_from) else 0.0, 5),
                pl_mw=round(pl, 6),
                ql_mvar=round(ql, 6),
                voltage_drop_percent=round(vdrop_pct, 3),
                overloaded=is_over,
            )
        )

    transformer_loadings: List[TransformerLoadingResult] = []
    overloaded_transformers: List[str] = []
    total_tx_pl_mw = 0.0
    total_tx_ql_mvar = 0.0

    for tx in network.transformers:
        idx = mapping.trafo_idx[tx.id]
        p_hv = float(net.res_trafo.at[idx, "p_hv_mw"])
        q_hv = float(net.res_trafo.at[idx, "q_hv_mvar"])
        p_lv = float(net.res_trafo.at[idx, "p_lv_mw"])
        q_lv = float(net.res_trafo.at[idx, "q_lv_mvar"])
        pl = float(net.res_trafo.at[idx, "pl_mw"])
        ql = float(net.res_trafo.at[idx, "ql_mvar"])
        loading_pct = float(net.res_trafo.at[idx, "loading_percent"])
        if math.isnan(loading_pct):
            loading_pct = 0.0
        if math.isnan(pl):
            pl = 0.0
        if math.isnan(ql):
            ql = 0.0
        total_tx_pl_mw += pl
        total_tx_ql_mvar += ql

        s_hv = math.hypot(p_hv if not math.isnan(p_hv) else 0.0, q_hv if not math.isnan(q_hv) else 0.0)
        s_lv = math.hypot(p_lv if not math.isnan(p_lv) else 0.0, q_lv if not math.isnan(q_lv) else 0.0)
        s_actual = max(s_hv, s_lv)
        is_over = tx.in_service and (loading_pct > tx.max_loading_percent)
        if is_over:
            overloaded_transformers.append(f"{tx.id}: {loading_pct:.2f}% > {tx.max_loading_percent:.1f}%")

        transformer_loadings.append(
            TransformerLoadingResult(
                transformer_id=tx.id,
                name=tx.name,
                hv_bus_id=tx.hv_bus_id,
                lv_bus_id=tx.lv_bus_id,
                sn_mva=tx.sn_mva,
                s_actual_mva=round(s_actual, 4),
                i_hv_a=round(float(net.res_trafo.at[idx, "i_hv_ka"]) * 1000, 3) if math.isfinite(net.res_trafo.at[idx, "i_hv_ka"]) else None,
                i_lv_a=round(float(net.res_trafo.at[idx, "i_lv_ka"]) * 1000, 3) if math.isfinite(net.res_trafo.at[idx, "i_lv_ka"]) else None,
                p_hv_mw=round(p_hv if not math.isnan(p_hv) else 0.0, 5),
                q_hv_mvar=round(q_hv if not math.isnan(q_hv) else 0.0, 5),
                p_lv_mw=round(p_lv if not math.isnan(p_lv) else 0.0, 5),
                q_lv_mvar=round(q_lv if not math.isnan(q_lv) else 0.0, 5),
                pl_mw=round(pl, 6),
                ql_mvar=round(ql, 6),
                loading_percent=loading_pct,
                max_allowed_loading_percent=tx.max_loading_percent,
                overloaded=is_over,
            )
        )

    # Power balance calculation directly from solver results
    grid_p = float(net.res_ext_grid["p_mw"].sum()) if len(net.res_ext_grid) else 0.0
    grid_q = float(net.res_ext_grid["q_mvar"].sum()) if len(net.res_ext_grid) else 0.0
    gen_p = float(net.res_gen["p_mw"].sum()) if len(net.res_gen) else 0.0
    gen_q = float(net.res_gen["q_mvar"].sum()) if len(net.res_gen) else 0.0
    sgen_p = float(net.res_sgen["p_mw"].sum()) if len(net.res_sgen) else 0.0
    sgen_q = float(net.res_sgen["q_mvar"].sum()) if len(net.res_sgen) else 0.0
    storage_p = float(net.res_storage["p_mw"].sum()) if len(net.res_storage) else 0.0
    storage_q = float(net.res_storage["q_mvar"].sum()) if len(net.res_storage) else 0.0
    load_p = float(net.res_load["p_mw"].sum()) if len(net.res_load) else 0.0
    load_q = float(net.res_load["q_mvar"].sum()) if len(net.res_load) else 0.0
    shunt_p = float(net.res_shunt["p_mw"].sum()) if len(net.res_shunt) else 0.0
    shunt_q = float(net.res_shunt["q_mvar"].sum()) if len(net.res_shunt) else 0.0

    # Storage p_mw > 0 means charging (demand), < 0 means discharging (generation)
    total_gen_mw = gen_p + sgen_p - min(0.0, storage_p)
    total_gen_mvar = gen_q + sgen_q - min(0.0, storage_q)
    total_demand_mw = load_p + shunt_p + max(0.0, storage_p)
    total_demand_mvar = load_q + shunt_q + max(0.0, storage_q)
    total_losses_mw = total_branch_pl_mw + total_tx_pl_mw
    total_losses_mvar = total_branch_ql_mvar + total_tx_ql_mvar

    p_mismatch = abs((grid_p + total_gen_mw) - (total_demand_mw + total_losses_mw))
    q_mismatch = abs((grid_q + total_gen_mvar) - (total_demand_mvar + total_losses_mvar))

    # Facility power factor at PCC (utility grid supply)
    facility_pf: Optional[float] = None
    s_grid = math.hypot(grid_p, grid_q)
    if s_grid > 1e-6:
        facility_pf = abs(grid_p) / s_grid

    power_balance = PowerBalanceResult(
        total_grid_import_mw=round(grid_p, 5),
        total_grid_import_mvar=round(grid_q, 5),
        total_generation_mw=round(total_gen_mw, 5),
        total_generation_mvar=round(total_gen_mvar, 5),
        total_load_mw=round(load_p, 5),
        total_load_mvar=round(load_q, 5),
        total_shunt_q_mvar=round(shunt_q, 5),
        total_losses_mw=round(total_losses_mw, 6),
        total_losses_mvar=round(total_losses_mvar, 6),
        active_power_mismatch_mw=round(p_mismatch, 7),
        reactive_power_mismatch_mvar=round(q_mismatch, 7),
        balanced=p_mismatch < 1e-3 and q_mismatch < 1e-3,
        facility_power_factor=facility_pf,
    )

    return LoadFlowOutput(
        algorithm=algorithm,
        input_model_hash=model_hash,
        converged=True,
        status="converged",
        execution_time_ms=round(elapsed, 3),
        bus_voltages=bus_voltages,
        branch_loadings=branch_loadings,
        transformer_loadings=transformer_loadings,
        power_balance=power_balance,
        voltage_violations=voltage_violations,
        overloaded_branches=overloaded_branches,
        overloaded_transformers=overloaded_transformers,
        assumptions=mapping.assumptions,
        limitations=limitations,
    )
