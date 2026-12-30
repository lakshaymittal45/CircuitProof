"""Staged Optimization Engine using Pyomo + HiGHS (MILP) & AC Power-Flow Evaluation.

Follows the 6-stage pipeline:
1. Generate / receive discrete candidate architectures & equipment combinations.
2. Apply graph & logical feasibility filters.
3. Formulate discrete MILP selection model in Pyomo and solve with HiGHS.
4. Evaluate candidates via AC load flow (pandapower) & N-1 contingency.
5. Reject candidates violating hard nonlinear electrical constraints.
6. Rank feasible candidates transparently with objective breakdown & optimality gap.
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional
import pyomo.environ as pyo
from pydantic import BaseModel, Field

from app.engineering.architecture_generation.generator import GeneratedArchitecture
from app.engineering.contingency.analyzer import run_n_minus_1_contingency
from app.engineering.load_flow.solver import LoadFlowOutput, run_load_flow
from app.engineering.requirements.spec import EngineeringSpecification


class OptimizationWeights(BaseModel):
    capex_weight: float = Field(default=1.0, ge=0.0)
    loss_weight_lambda1: float = Field(default=1500.0, ge=0.0, description="USD equivalent per kW of peak loss (annualized)")
    voltage_dev_weight_lambda2: float = Field(default=25000.0, ge=0.0, description="Penalty per 0.01 pu max voltage deviation")
    reliability_weight_lambda3: float = Field(default=100000.0, ge=0.0, description="Penalty if N-1 requirement not met")


class EvaluatedCandidateResult(BaseModel):
    architecture_id: str
    name: str
    topology_type: str
    capex_usd: float
    losses_kw: float
    max_voltage_dev_pu: float
    max_transformer_loading_pct: float
    max_cable_loading_pct: float
    n_minus_1_feasible: bool
    ac_feasible: bool
    constraint_violations: List[str] = Field(default_factory=list)
    objective_value: float
    rank: Optional[int] = None


class OptimizationOutput(BaseModel):
    solver_name: str = "pyomo+appsi_highs"
    status: str  # "optimal" | "feasible" | "infeasible" | "error"
    execution_time_ms: float
    objective_value: Optional[float] = None
    optimality_gap: Optional[float] = None
    best_architecture_id: Optional[str] = None
    weights: OptimizationWeights
    ranked_candidates: List[EvaluatedCandidateResult] = Field(default_factory=list)
    rejected_candidates: List[EvaluatedCandidateResult] = Field(default_factory=list)
    explanation: str


def run_design_optimization(
    candidates: List[GeneratedArchitecture],
    spec: EngineeringSpecification,
    weights: Optional[OptimizationWeights] = None,
) -> OptimizationOutput:
    """Evaluate all candidate architectures via AC power flow and solve discrete MILP with Pyomo + HiGHS."""
    t0 = time.perf_counter()
    w = weights or OptimizationWeights()

    # Adjust weights automatically if user specified cost priority and didn't override
    if weights is None:
        if spec.economics.cost_priority == "minimize_capex":
            w = OptimizationWeights(capex_weight=1.0, loss_weight_lambda1=300.0, voltage_dev_weight_lambda2=5000.0)
        elif spec.economics.cost_priority == "minimize_losses":
            w = OptimizationWeights(capex_weight=0.5, loss_weight_lambda1=4000.0, voltage_dev_weight_lambda2=40000.0)
        elif spec.economics.cost_priority == "maximize_reliability":
            w = OptimizationWeights(capex_weight=0.5, loss_weight_lambda1=1000.0, reliability_weight_lambda3=250000.0)

    if not candidates:
        return OptimizationOutput(
            status="infeasible",
            execution_time_ms=0.0,
            weights=w,
            explanation="No candidate architectures supplied to optimization engine.",
        )

    evaluated: List[EvaluatedCandidateResult] = []
    feasible_list: List[EvaluatedCandidateResult] = []
    rejected_list: List[EvaluatedCandidateResult] = []

    for cand in candidates:
        violations: List[str] = []
        if not cand.validation.is_valid:
            violations.extend(e.message for e in cand.validation.errors)
            res = EvaluatedCandidateResult(
                architecture_id=cand.architecture_id,
                name=cand.name,
                topology_type=cand.topology_type,
                capex_usd=cand.estimated_capex_usd,
                losses_kw=0.0,
                max_voltage_dev_pu=1.0,
                max_transformer_loading_pct=0.0,
                max_cable_loading_pct=0.0,
                n_minus_1_feasible=False,
                ac_feasible=False,
                constraint_violations=violations,
                objective_value=float("inf"),
            )
            rejected_list.append(res)
            continue

        lf: LoadFlowOutput = run_load_flow(
            cand.network,
            v_min_override_pu=spec.constraints.v_min_pu,
            v_max_override_pu=spec.constraints.v_max_pu,
        )
        if not lf.converged:
            violations.append(f"AC power flow did not converge: {lf.error_message}")
            res = EvaluatedCandidateResult(
                architecture_id=cand.architecture_id,
                name=cand.name,
                topology_type=cand.topology_type,
                capex_usd=cand.estimated_capex_usd,
                losses_kw=0.0,
                max_voltage_dev_pu=1.0,
                max_transformer_loading_pct=0.0,
                max_cable_loading_pct=0.0,
                n_minus_1_feasible=False,
                ac_feasible=False,
                constraint_violations=violations,
                objective_value=float("inf"),
            )
            rejected_list.append(res)
            continue

        losses_kw = round((lf.power_balance.total_losses_mw * 1000.0) if lf.power_balance else 0.0, 4)
        max_v_dev = max((abs(b.vm_pu - 1.0) for b in lf.bus_voltages), default=0.0)
        max_tx_load = max((t.loading_percent for t in lf.transformer_loadings), default=0.0)
        max_cbl_load = max((b.loading_percent for b in lf.branch_loadings), default=0.0)

        violations.extend(lf.voltage_violations)
        if not lf.power_balance or not lf.power_balance.balanced:
            violations.append("Active or reactive power balance is unconfirmed.")
        for tx in lf.transformer_loadings:
            limit = min(spec.constraints.max_transformer_loading_percent, tx.max_allowed_loading_percent)
            if tx.loading_percent > limit:
                violations.append(f"{tx.transformer_id}: {tx.loading_percent:.6f}% exceeds {limit:g}%")
        for branch in lf.branch_loadings:
            limit = min(spec.constraints.max_cable_loading_percent, branch.max_allowed_loading_percent)
            if branch.loading_percent > limit:
                violations.append(f"{branch.branch_id}: {branch.loading_percent:.6f}% exceeds {limit:g}%")
        for cable in cand.network.cables:
            if cable.in_service and not cable.installation_method:
                violations.append(f"{cable.id}: missing cable installation data.")

        if spec.economics.max_budget_usd is not None and cand.estimated_capex_usd > spec.economics.max_budget_usd:
            violations.append(
                f"CAPEX ${cand.estimated_capex_usd:,.2f} exceeds budget ${spec.economics.max_budget_usd:,.2f}"
            )

        n1_ok = True
        if spec.reliability.n_minus_1_required:
            cont = run_n_minus_1_contingency(cand.network)
            n1_ok = cont.n_minus_1_passed
            if not n1_ok:
                failed_ev = [e.outage_element_id for e in cont.events if e.status != "PASS"]
                violations.append(f"Failed N-1 contingency for: {failed_ev}")

        n1_penalty = 0.0 if n1_ok else 1.0
        obj = (
            w.capex_weight * cand.estimated_capex_usd
            + w.loss_weight_lambda1 * losses_kw
            + w.voltage_dev_weight_lambda2 * (max_v_dev * 100.0)
            + w.reliability_weight_lambda3 * n1_penalty
        )

        ac_feasible = len(violations) == 0
        res = EvaluatedCandidateResult(
            architecture_id=cand.architecture_id,
            name=cand.name,
            topology_type=cand.topology_type,
            capex_usd=cand.estimated_capex_usd,
            losses_kw=losses_kw,
            max_voltage_dev_pu=round(max_v_dev, 5),
            max_transformer_loading_pct=round(max_tx_load, 2),
            max_cable_loading_pct=round(max_cbl_load, 2),
            n_minus_1_feasible=n1_ok,
            ac_feasible=ac_feasible,
            constraint_violations=violations,
            objective_value=round(obj, 2),
        )
        evaluated.append(res)
        if ac_feasible:
            feasible_list.append(res)
        else:
            rejected_list.append(res)

    if not feasible_list:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return OptimizationOutput(
            status="infeasible",
            execution_time_ms=round(elapsed, 3),
            weights=w,
            ranked_candidates=[],
            rejected_candidates=rejected_list,
            explanation=(
                "No candidate architecture satisfied all electrical, N-1, and budget constraints. "
                f"Rejected {len(rejected_list)} candidate(s)."
            ),
        )

    # Solve discrete MILP over feasible candidate set using Pyomo + appsi_highs
    solver = pyo.SolverFactory("appsi_highs")
    if not solver.available():
        elapsed = (time.perf_counter() - t0) * 1000.0
        return OptimizationOutput(
            status="error",
            execution_time_ms=round(elapsed, 3),
            weights=w,
            explanation="HiGHS solver (appsi_highs) is unavailable in current environment.",
        )

    idx_map: Dict[int, EvaluatedCandidateResult] = {i: c for i, c in enumerate(feasible_list)}
    m = pyo.ConcreteModel(name="CircuitProof_Architecture_Selection")
    m.K = pyo.Set(initialize=list(idx_map.keys()))
    m.y = pyo.Var(m.K, domain=pyo.Binary)
    m.obj = pyo.Objective(
        expr=sum(idx_map[k].objective_value * m.y[k] for k in m.K),
        sense=pyo.minimize,
    )
    m.select_one = pyo.Constraint(expr=sum(m.y[k] for k in m.K) == 1)

    if spec.economics.max_budget_usd is not None:
        m.budget = pyo.Constraint(
            expr=sum(idx_map[k].capex_usd * m.y[k] for k in m.K) <= spec.economics.max_budget_usd
        )

    result = solver.solve(m)
    term_cond = str(
        getattr(result, "termination_condition", None)
        or getattr(getattr(result, "solver", None), "termination_condition", "unknown")
    )

    chosen_k = 0
    for k in m.K:
        if pyo.value(m.y[k]) > 0.5:
            chosen_k = k
            break

    best_cand = idx_map[chosen_k]
    sorted_feasible = sorted(feasible_list, key=lambda c: c.objective_value)
    for rank_idx, c in enumerate(sorted_feasible, start=1):
        c.rank = rank_idx

    elapsed = (time.perf_counter() - t0) * 1000.0
    gap = getattr(result, "gap", 0.0)
    if gap is None:
        gap = 0.0

    return OptimizationOutput(
        solver_name="pyomo+appsi_highs",
        status="optimal" if "optimal" in term_cond.lower() else "feasible",
        execution_time_ms=round(elapsed, 3),
        objective_value=best_cand.objective_value,
        optimality_gap=float(gap),
        best_architecture_id=best_cand.architecture_id,
        weights=w,
        ranked_candidates=sorted_feasible,
        rejected_candidates=rejected_list,
        explanation=(
            f"HiGHS solved discrete selection MILP ({term_cond}) across {len(feasible_list)} AC-feasible "
            f"candidate(s) (rejected {len(rejected_list)} infeasible). Best candidate: {best_cand.name} "
            f"(CAPEX=${best_cand.capex_usd:,.2f}, losses={best_cand.losses_kw:.2f} kW, obj={best_cand.objective_value:,.2f}). "
            "Optimality is guaranteed over the discrete evaluated candidate set, not global continuous space."
        ),
    )
