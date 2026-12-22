"""Multi-Scenario Operating Condition Simulator.

Evaluates 10 standard industrial operating scenarios on temporary copies of the
canonical model and compares voltages, loading, losses, and ProofCheck status
against the Normal Operation baseline.
"""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.contingency.analyzer import _evaluate_outage
from app.engineering.load_flow.solver import LoadFlowOutput, run_load_flow
from app.engineering.requirements.spec import EngineeringSpecification
from app.engineering.verification.proofcheck import ProofCheckReport, run_proofcheck


SUPPORTED_SCENARIOS = [
    "normal",
    "peak_demand",
    "reduced_power_factor",
    "transformer_outage",
    "feeder_outage",
    "generator_outage",
    "reduced_renewable",
    "max_renewable",
    "additional_industrial_load",
    "n_minus_1_contingency",
]


class ScenarioResult(BaseModel):
    scenario_key: str
    scenario_name: str
    description: str
    is_assumption_based: bool
    assumptions: List[str] = Field(default_factory=list)
    converged: bool
    min_voltage_pu: Optional[float] = None
    max_voltage_pu: Optional[float] = None
    max_transformer_loading_pct: Optional[float] = None
    max_cable_loading_pct: Optional[float] = None
    total_losses_kw: Optional[float] = None
    verification_counts: Dict[str, int] = Field(default_factory=dict)
    overall_passed: bool
    delta_vs_normal: Dict[str, float] = Field(default_factory=dict)
    notes: str = ""


def _summarize_lf(lf: LoadFlowOutput, pc: ProofCheckReport) -> tuple:
    vms = [b.vm_pu for b in lf.bus_voltages]
    min_v = min(vms) if vms else None
    max_v = max(vms) if vms else None
    max_tx = max((t.loading_percent for t in lf.transformer_loadings), default=0.0)
    max_cbl = max((c.loading_percent for c in lf.branch_loadings), default=0.0)
    losses_kw = round((lf.power_balance.total_losses_mw * 1000.0) if lf.power_balance else 0.0, 3)
    return min_v, max_v, max_tx, max_cbl, losses_kw, pc.counts


def run_operating_scenarios(
    network: ElectricalNetwork,
    spec: EngineeringSpecification,
    scenario_keys: Optional[List[str]] = None,
) -> List[ScenarioResult]:
    keys = scenario_keys or SUPPORTED_SCENARIOS
    results: List[ScenarioResult] = []

    # Always compute Normal baseline first for deltas
    base_lf = run_load_flow(network, v_min_override_pu=spec.constraints.v_min_pu, v_max_override_pu=spec.constraints.v_max_pu)
    base_pc = run_proofcheck(network, spec, lf_output=base_lf)
    b_min_v, b_max_v, b_tx, b_cbl, b_loss, _ = _summarize_lf(base_lf, base_pc)

    for key in keys:
        mod = deepcopy(network)
        assumptions: List[str] = []
        is_assumed = False
        name = key.replace("_", " ").title()
        desc = ""

        if key == "normal":
            desc = "Base rated demand and normal switching state."
        elif key == "peak_demand":
            is_assumed = True
            desc = "Peak industrial demand (+15% active/reactive load stress test)."
            assumptions.append("ASSUMPTION: Peak demand modeled as 1.15x base connected demand.")
            for ld in mod.loads:
                ld.p_mw = round(ld.p_mw * 1.15, 5)
                ld.q_mvar = round(ld.q_mvar * 1.15, 5)
        elif key == "reduced_power_factor":
            is_assumed = True
            desc = "Degraded inductive plant power factor (PF = 0.78)."
            assumptions.append("ASSUMPTION: Load power factor degraded to 0.78 lagging.")
            tan_78 = math.tan(math.acos(0.78))
            for ld in mod.loads:
                ld.power_factor = 0.78
                ld.q_mvar = round(ld.p_mw * tan_78, 5)
        elif key == "transformer_outage":
            desc = "Loss of primary transformer TX_1."
            if mod.transformers:
                ev = _evaluate_outage(mod, "transformer", mod.transformers[0].id, "Transformer Outage")
                results.append(ScenarioResult(
                    scenario_key=key,
                    scenario_name=name,
                    description=desc,
                    is_assumption_based=False,
                    converged=ev.converged,
                    overall_passed=(ev.status == "PASS"),
                    verification_counts={"PASS": 1 if ev.status == "PASS" else 0, "FAIL": 0 if ev.status == "PASS" else 1},
                    notes=ev.explanation,
                ))
                continue
        elif key == "feeder_outage":
            desc = "Loss of first feeder cable."
            if mod.cables:
                ev = _evaluate_outage(mod, "cable", mod.cables[0].id, "Feeder Outage")
                results.append(ScenarioResult(
                    scenario_key=key,
                    scenario_name=name,
                    description=desc,
                    is_assumption_based=False,
                    converged=ev.converged,
                    overall_passed=(ev.status == "PASS"),
                    verification_counts={"PASS": 1 if ev.status == "PASS" else 0, "FAIL": 0 if ev.status == "PASS" else 1},
                    notes=ev.explanation,
                ))
                continue
        elif key == "generator_outage":
            desc = "Backup/local generator unavailable during grid operation."
            for g in mod.generators:
                g.in_service = False
        elif key == "reduced_renewable":
            is_assumed = True
            desc = "Cloudy conditions: Solar PV output reduced to 15% of rated kWp."
            assumptions.append("ASSUMPTION: Solar PV output scaled to 0.15 pu.")
            for sg in mod.static_generators:
                sg.p_mw = round(sg.p_mw * 0.15, 5)
        elif key == "max_renewable":
            is_assumed = True
            desc = "High irradiance + light plant load (40% load, 100% PV)."
            assumptions.append("ASSUMPTION: Light load 40% combined with 100% rated PV injection to test overvoltage.")
            for ld in mod.loads:
                ld.p_mw = round(ld.p_mw * 0.40, 5)
                ld.q_mvar = round(ld.q_mvar * 0.40, 5)
        elif key == "additional_industrial_load":
            is_assumed = True
            desc = "Future expansion: +250 kW motor/process load added to critical panel."
            assumptions.append("ASSUMPTION: Additional 250 kW @ 0.85 PF load added to primary load bus.")
            if mod.loads:
                mod.loads[0].p_mw = round(mod.loads[0].p_mw + 0.25, 5)
                mod.loads[0].q_mvar = round(mod.loads[0].q_mvar + 0.25 * math.tan(math.acos(0.85)), 5)
        elif key == "n_minus_1_contingency":
            desc = "Loss of utility grid source with backup transfer (if equipped)."
            if mod.grid_sources:
                ev = _evaluate_outage(mod, "grid_source", mod.grid_sources[0].id, "Utility Grid Outage")
                results.append(ScenarioResult(
                    scenario_key=key,
                    scenario_name=name,
                    description=desc,
                    is_assumption_based=False,
                    converged=ev.converged,
                    overall_passed=(ev.status == "PASS"),
                    verification_counts={"PASS": 1 if ev.status == "PASS" else 0, "FAIL": 0 if ev.status == "PASS" else 1},
                    notes=ev.explanation,
                ))
                continue

        lf = run_load_flow(mod, v_min_override_pu=spec.constraints.v_min_pu, v_max_override_pu=spec.constraints.v_max_pu)
        pc = run_proofcheck(mod, spec, lf_output=lf)
        min_v, max_v, max_tx, max_cbl, losses_kw, counts = _summarize_lf(lf, pc)

        deltas: Dict[str, float] = {}
        if min_v is not None and b_min_v is not None:
            deltas["min_voltage_pu_delta"] = round(min_v - b_min_v, 5)
        if b_loss is not None:
            deltas["losses_kw_delta"] = round(losses_kw - b_loss, 3)
        deltas["max_tx_loading_pct_delta"] = round(max_tx - b_tx, 2)

        results.append(
            ScenarioResult(
                scenario_key=key,
                scenario_name=name,
                description=desc,
                is_assumption_based=is_assumed,
                assumptions=assumptions,
                converged=lf.converged,
                min_voltage_pu=min_v,
                max_voltage_pu=max_v,
                max_transformer_loading_pct=max_tx,
                max_cable_loading_pct=max_cbl,
                total_losses_kw=losses_kw,
                verification_counts=counts,
                overall_passed=pc.overall_verified,
                delta_vs_normal=deltas,
                notes="Converged & verified." if lf.converged else (lf.error_message or "Failed to converge."),
            )
        )

    return results
