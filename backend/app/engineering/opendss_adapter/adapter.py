"""Canonical ElectricalNetwork -> OpenDSS Adapter & Cross-Validation Engine."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.solver import LoadFlowOutput, run_load_flow


class BusComparisonItem(BaseModel):
    bus_id: str
    vn_kv: float
    pandapower_vm_pu: float
    opendss_vm_pu: float
    abs_diff_pu: float


class CrossValidationReport(BaseModel):
    input_model_hash: str
    pandapower_version: str
    opendss_version: str
    pandapower_converged: bool
    opendss_converged: bool
    execution_time_ms: float
    max_voltage_diff_pu: float
    mean_voltage_diff_pu: float
    pandapower_losses_kw: float
    opendss_losses_kw: float
    loss_diff_kw: float
    bus_comparisons: List[BusComparisonItem] = Field(default_factory=list)
    dss_script: str = ""
    expected_differences: List[str] = Field(default_factory=list)
    agreement_within_tolerance: bool
    tolerance_pu: float = 0.005


def generate_opendss_script(network: ElectricalNetwork) -> str:
    """Convert canonical ElectricalNetwork into an OpenDSS circuit script."""
    bus_v_map = {b.id: b.voltage_level_kv for b in network.buses}
    slack_gs = next((g for g in network.grid_sources if g.in_service), None)
    base_kv = slack_gs.voltage_level_kv if slack_gs else network.buses[0].voltage_level_kv
    slack_bus = slack_gs.bus_id if slack_gs else network.buses[0].id
    pu_v = slack_gs.vm_pu if slack_gs else 1.0
    # Use a stiff ideal slack source (1e8 MVA) so OpenDSS fixes V_slack = pu_v
    # identically to pandapower's ext_grid during AC load-flow cross-validation.
    mvasc3 = 1e8
    mvasc1 = 1e8

    lines: List[str] = [
        "Clear",
        f'New Circuit.{network.network_id} bus1={slack_bus} basekv={base_kv} pu={pu_v} '
        f'phases=3 mvasc3={mvasc3} mvasc1={mvasc1} basefreq={network.frequency_hz}',
    ]

    # Bus-tie switches modeled as very low-impedance lines (1e-5 ohm)
    for sw in network.switches:
        if sw.in_service and sw.closed and sw.element_type == "bus":
            lines.append(
                f"New Line.{sw.id} bus1={sw.bus_id} bus2={sw.element_id} phases=3 "
                f"r1=0.00001 x1=0.00001 r0=0.00001 x0=0.00001 c1=0 c0=0 length=1 units=km"
            )

    # Transformers
    for tx in network.transformers:
        if not tx.in_service:
            continue
        connections = "wye, wye" if tx.vector_group == "Yyn0" else "delta, wye"
        lead_lag = "lead" if tx.vector_group == "Dyn11" else "lag"
        kva = tx.sn_mva * 1000.0
        xhl = max(0.01, math.sqrt(max(0.0, tx.vk_percent**2 - tx.vkr_percent**2)))
        pct_load_loss = tx.vkr_percent
        pct_noload_loss = (tx.pfe_kw / kva) * 100.0 if kva > 0 else 0.0
        lines.append(
            f"New Transformer.{tx.id} phases=3 windings=2 "
            f"buses=({tx.hv_bus_id}, {tx.lv_bus_id}) "
            f"conns=({connections}) leadlag={lead_lag} kvs=({tx.vn_hv_kv}, {tx.vn_lv_kv}) "
            f"kvas=({kva}, {kva}) xhl={xhl:.4f} %loadloss={pct_load_loss:.4f} "
            f"%noloadloss={pct_noload_loss:.4f} %imag={tx.i0_percent:.4f}"
        )

    # Cables & Lines
    for br in [*network.cables, *network.lines]:
        if not br.in_service:
            continue
        r1 = br.r_ohm_per_km / br.parallel_runs
        x1 = br.x_ohm_per_km / br.parallel_runs
        c1_nf = br.c_nf_per_km * br.parallel_runs
        lines.append(
            f"New Line.{br.id} bus1={br.from_bus_id} bus2={br.to_bus_id} phases=3 "
            f"r1={r1:.6f} x1={x1:.6f} r0={r1*3.0:.6f} x0={x1*3.0:.6f} "
            f"c1={c1_nf:.3f} c0={c1_nf*0.5:.3f} length={br.length_km} units=km "
            f"normamps={br.max_i_ka * 1000.0 * br.parallel_runs:.2f}"
        )

    # Loads (constant PQ with wide vminpu/vmaxpu to match standard NR load flow)
    for ld in network.loads:
        if not ld.in_service:
            continue
        kv = bus_v_map.get(ld.bus_id, ld.voltage_level_kv)
        kw = ld.p_mw * ld.demand_factor * 1000.0
        kvar = ld.q_mvar * ld.demand_factor * 1000.0
        lines.append(
            f"New Load.{ld.id} bus1={ld.bus_id} phases=3 kv={kv} kw={kw:.4f} kvar={kvar:.4f} "
            f"model=1 vminpu=0.7 vmaxpu=1.3"
        )

    # Static Generators (PV)
    for sg in network.static_generators:
        if not sg.in_service:
            continue
        kv = bus_v_map.get(sg.bus_id, sg.voltage_level_kv)
        lines.append(
            f"New Generator.{sg.id} bus1={sg.bus_id} phases=3 kv={kv} kw={sg.p_mw*1000.0:.4f} "
            f"kvar={sg.q_mvar*1000.0:.4f} model=1 vminpu=0.7 vmaxpu=1.3"
        )

    # Battery Storage (modeled as active power injection/absorption at steady-state snapshot)
    for bess in network.battery_storages:
        if not bess.in_service:
            continue
        kv = bus_v_map.get(bess.bus_id, bess.voltage_level_kv)
        if bess.p_mw >= 0:
            lines.append(
                f"New Generator.{bess.id} bus1={bess.bus_id} phases=3 kv={kv} kw={bess.p_mw*1000.0:.4f} kvar=0 model=1"
            )
        else:
            lines.append(
                f"New Load.{bess.id}_CHG bus1={bess.bus_id} phases=3 kv={kv} kw={abs(bess.p_mw)*1000.0:.4f} kvar=0 model=1"
            )

    # Shunt Capacitors
    for cap in network.shunt_capacitors:
        if not cap.in_service or cap.step_active <= 0:
            continue
        frac = cap.step_active / cap.steps if cap.steps > 0 else 1.0
        kv = bus_v_map.get(cap.bus_id, cap.voltage_level_kv)
        lines.append(
            f"New Capacitor.{cap.id} bus1={cap.bus_id} phases=3 kv={kv} kvar={cap.q_mvar * frac * 1000.0:.4f}"
        )

    v_bases = sorted({round(b.voltage_level_kv, 6) for b in network.buses}, reverse=True)
    lines.append(f"Set Voltagebases={v_bases}")
    lines.append("Calcvoltagebases")
    lines.append("Solve")
    return "\n".join(lines)


def run_opendss_cross_validation(
    network: ElectricalNetwork,
    pandapower_lf: Optional[LoadFlowOutput] = None,
    tolerance_pu: float = 0.005,
) -> CrossValidationReport:
    """Run both pandapower and OpenDSS on the canonical network and compare results."""
    # OpenDSS loads a native Windows DLL. Keep it out of module import time so
    # the API and all pandapower-backed features remain usable when the optional
    # cross-validation runtime is unavailable or unstable on a host platform.
    try:
        import opendssdirect as dss
    except Exception as exc:
        raise RuntimeError(
            "OpenDSS cross-validation requires a working opendssdirect runtime"
        ) from exc
    t0 = time.perf_counter()
    model_hash = network.compute_model_hash()
    pp_lf = pandapower_lf or run_load_flow(network)
    script = generate_opendss_script(network)

    dss.Text.Command("Clear")
    for cmd in script.splitlines():
        if cmd.strip() and cmd.strip() != "Clear":
            dss.Text.Command(cmd)

    dss_converged = bool(dss.Solution.Converged())
    dss_ver = dss.Basic.Version().splitlines()[0]

    # Collect OpenDSS bus voltages (positive sequence / average phase pu)
    dss_bus_pu: Dict[str, float] = {}
    for b in network.buses:
        dss.Circuit.SetActiveBus(b.id)
        pu_mags = dss.Bus.puVmagAngle()[0::2]
        if pu_mags:
            dss_bus_pu[b.id] = sum(pu_mags[:3]) / min(3, len(pu_mags))
        else:
            dss_bus_pu[b.id] = 0.0

    # Total losses in kW (OpenDSS returns Watts)
    losses_w, _losses_var = dss.Circuit.Losses()
    dss_losses_kw = round(losses_w / 1000.0, 4)
    pp_losses_kw = round((pp_lf.power_balance.total_losses_mw * 1000.0) if pp_lf.power_balance else 0.0, 4)

    comparisons: List[BusComparisonItem] = []
    diffs: List[float] = []
    for bv in pp_lf.bus_voltages:
        ov = dss_bus_pu.get(bv.bus_id, 0.0)
        diff = abs(bv.vm_pu - ov)
        diffs.append(diff)
        comparisons.append(
            BusComparisonItem(
                bus_id=bv.bus_id,
                vn_kv=bv.vn_kv,
                pandapower_vm_pu=round(bv.vm_pu, 5),
                opendss_vm_pu=round(ov, 5),
                abs_diff_pu=round(diff, 6),
            )
        )

    max_diff = max(diffs) if diffs else 0.0
    mean_diff = (sum(diffs) / len(diffs)) if diffs else 0.0
    elapsed = (time.perf_counter() - t0) * 1000.0

    expected_diffs = [
        "OpenDSS models a finite slack source impedance from mvasc3 (default 100,000 MVA if unspecified) whereas pandapower ext_grid is an ideal stiff slack bus during AC power flow.",
        "Transformer magnetizing/core-loss branch topology differs slightly between pandapower T-equivalent and OpenDSS multi-winding model.",
        "Bus-tie switches are ideal zero-impedance merged nodes in pandapower vs 1e-5 ohm links in OpenDSS.",
    ]

    return CrossValidationReport(
        input_model_hash=model_hash,
        pandapower_version=pp_lf.engine_version,
        opendss_version=dss_ver,
        pandapower_converged=pp_lf.converged,
        opendss_converged=dss_converged,
        execution_time_ms=round(elapsed, 3),
        max_voltage_diff_pu=round(max_diff, 6),
        mean_voltage_diff_pu=round(mean_diff, 6),
        pandapower_losses_kw=pp_losses_kw,
        opendss_losses_kw=dss_losses_kw,
        loss_diff_kw=round(abs(pp_losses_kw - dss_losses_kw), 4),
        bus_comparisons=comparisons,
        dss_script=script,
        expected_differences=expected_diffs,
        agreement_within_tolerance=(pp_lf.converged and dss_converged and max_diff <= tolerance_pu),
        tolerance_pu=tolerance_pu,
    )
