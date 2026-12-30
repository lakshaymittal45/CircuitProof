"""Reproducible, bounded operating-point tests. No claim about unsampled states."""

from __future__ import annotations

import itertools
import math
from typing import Literal

import pandapower
from pydantic import BaseModel, ConfigDict, Field

from app.engineering.canonical_model.catalog import get_catalog_by_category
from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.design_changes import propose
from app.engineering.load_flow.solver import run_load_flow
from app.engineering.requirements.spec import EngineeringSpecification


class Bounds(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    minimum_load_pct: float = Field(ge=10, le=100)
    maximum_load_pct: float = Field(ge=100, le=200)
    voltage_delta_pu: float = Field(ge=0, le=0.1)
    samples: Literal[3, 5] = 3

    def points(self, network: ElectricalNetwork) -> list[dict]:
        sources = [s for s in network.grid_sources if s.in_service]
        if not sources or not any(ld.in_service for ld in network.loads):
            raise ValueError("Select a grid-connected design with active loads.")
        d = self.voltage_delta_pu
        if any(s.vm_pu - d <= 0.8 or s.vm_pu + d >= 1.2 for s in sources):
            raise ValueError("The grid setpoint sweep would exceed the model range (0.8, 1.2) pu.")
        loads = [100, self.minimum_load_pct, self.maximum_load_pct]
        if self.samples == 5:
            loads.extend([(100 + p) / 2 for p in loads[1:3]])
        return [
            {"load_pct": float(p), "voltage_delta_pu": float(v)}
            for p, v in itertools.product(dict.fromkeys(loads), dict.fromkeys([0, -d, d]))
        ]


METHOD = "ac-sweep-v1"
LIMITS = [
    "Balanced steady-state AC at listed samples only. Load P and Q scale together.",
    "Grid voltage offsets apply to all in-service grid setpoints. Dispatch and switch positions are fixed.",
    "Trials change one component at a time for the largest relative overload. Costs are illustrative. No protection or constructability check.",
    "Checks cover voltage, power balance and continuous loading. No outage, protection or transient inference.",
]


def manifest(network, spec, version, architecture_id, bounds):
    return {
        "method": METHOD,
        "engine": "pandapower",
        "engine_version": pandapower.__version__,
        "algorithm": "nr",
        "architecture_id": architecture_id,
        "base_version_id": version.id,
        "base_version": version.version_number,
        "model_hash": network.compute_model_hash(),
        "spec_hash": spec.compute_hash(),
        "requirements": spec.model_dump(mode="json"),
        "bounds": bounds.model_dump(),
        "points": bounds.points(network),
        "assumptions": list(dict.fromkeys(network.assumptions + spec.explicit_assumptions)),
        "limitations": LIMITS,
    }


def evaluate(
    network: ElectricalNetwork,
    spec: EngineeringSpecification,
    load_pct: float = 100,
    voltage_delta_pu: float = 0,
) -> dict:
    candidate = network.model_copy(deep=True)
    for ld in candidate.loads:
        if ld.in_service:
            ld.p_mw *= load_pct / 100
            ld.q_mvar *= load_pct / 100
    for grid in candidate.grid_sources:
        if grid.in_service:
            grid.vm_pu += voltage_delta_pu
    c = spec.constraints
    result = run_load_flow(candidate, v_min_override_pu=c.v_min_pu, v_max_override_pu=c.v_max_pu)
    case = {
        "load_pct": load_pct,
        "voltage_delta_pu": voltage_delta_pu,
        "scenario_hash": candidate.compute_model_hash(),
        "outcome": "INCONCLUSIVE",
        "solver_status": result.status,
        "violations": [],
        "unknowns": [],
        "measurements": result.model_dump(mode="json", exclude={"execution_time_ms"}),
    }
    unknown = case["unknowns"]
    if not result.converged or not result.power_balance or not result.bus_voltages:
        unknown.append(result.error_message or "Incomplete AC solution.")
        return case
    if not result.power_balance.balanced:
        unknown.append("The AC solution does not meet the P/Q balance tolerance.")
        return case

    active = {component.id for component in candidate.all_components() if component.in_service}
    buses = [b for b in result.bus_voltages if b.bus_id in active]
    txs = [t for t in result.transformer_loadings if t.transformer_id in active]
    branches = [b for b in result.branch_loadings if b.branch_id in active]
    readings = [b.vm_pu for b in buses] + [r.loading_percent for r in txs + branches]
    expected = [*candidate.buses, *candidate.transformers, *candidate.cables, *candidate.lines]
    if (
        not buses
        or len(readings) != sum(o.in_service for o in expected)
        or not all(map(math.isfinite, readings))
    ):
        unknown.append("Missing or nonfinite in-service measurements.")
        return case
    case.update(
        min_pu=min(b.vm_pu for b in buses),
        max_pu=max(b.vm_pu for b in buses),
        tx_pct=max((t.loading_percent for t in txs), default=None),
        feeder_pct=max((b.loading_percent for b in branches), default=None),
        losses_kw=round(result.power_balance.total_losses_mw * 1000, 3),
        demand_kw=round(result.power_balance.total_load_mw * 1000, 3),
    )

    def violation(rule, component, value, relation, limit, unit, investigate):
        case["violations"].append(
            dict(
                rule=rule,
                component=component,
                value=value,
                relation=relation,
                limit=limit,
                unit=unit,
                investigate=investigate,
            )
        )

    for bus in buses:
        if bus.vm_pu < c.v_min_pu or bus.vm_pu > c.v_max_pu:
            low = bus.vm_pu < c.v_min_pu
            violation(
                "LF-002",
                bus.bus_id,
                bus.vm_pu,
                ">=" if low else "<=",
                c.v_min_pu if low else c.v_max_pu,
                "pu",
                "Compare upstream voltage and feeder drop at the same demand.",
            )
    for tx in txs:
        limit = min(c.max_transformer_loading_percent, tx.max_allowed_loading_percent)
        if tx.loading_percent > limit:
            violation(
                "LF-004",
                tx.transformer_id,
                tx.loading_percent,
                "<=",
                limit,
                "%",
                "Compare a higher catalogue rating and review fault duty and protection.",
            )
    unconfirmed = {b.id for b in candidate.cables if not b.installation_method}
    for branch in branches:
        if branch.branch_id in unconfirmed:
            unknown.append(f"{branch.branch_id}: installation data missing.")
            continue
        limit = min(c.max_cable_loading_percent, branch.max_allowed_loading_percent)
        if branch.loading_percent > limit:
            violation(
                "LF-005",
                branch.branch_id,
                branch.loading_percent,
                "<=",
                limit,
                "%",
                "Compare parallel runs and confirm installation derating.",
            )
    case["outcome"] = (
        "VIOLATION"
        if case["violations"]
        else "INCONCLUSIVE"
        if unknown
        else "NO_VIOLATION_OBSERVED"
    )
    return case


def sample_with_trials(network: ElectricalNetwork, spec: EngineeringSpecification, **point) -> dict:
    """Independently test up to two substitutions at the original operating point."""
    case = evaluate(network, spec, **point)
    case["trials"] = []
    eligible = {obj.id for obj in [*network.transformers, *network.cables]}
    overloads = [
        v
        for v in case["violations"]
        if v["rule"] in ("LF-004", "LF-005") and v["component"] in eligible and v["limit"] > 0
    ]
    if not overloads:
        return case
    target = max(overloads, key=lambda v: v["value"] / v["limit"])
    name = target["component"]
    item = network.component_map()[name]
    transformer = target["rule"] == "LF-004"
    if transformer:
        sizes = sorted(
            {
                entry.rated_capacity
                for entry in get_catalog_by_category("transformer")
                if entry.rated_capacity > 1000 * item.sn_mva
            }
        )
        commands = [f"change {name} to {size:g} kVA" for size in sizes]
    else:
        commands = [f"set {name} to {item.parallel_runs + extra} runs" for extra in (1, 2)]
    for command in commands:
        try:
            revised, cost = propose(network, command)
        except ValueError:
            continue
        solved = evaluate(revised, spec, **point)
        key, id_key = (
            ("transformer_loadings", "transformer_id")
            if transformer
            else ("branch_loadings", "branch_id")
        )
        loading = next(
            (v["loading_percent"] for v in solved["measurements"][key] if v[id_key] == name), None
        )
        case["trials"].append(
            {
                "instruction": command,
                "cost_delta": cost,
                "component": name,
                "before_pct": target["value"],
                "limit_pct": target["limit"],
                "after_pct": loading,
                "scenario_hash": solved["scenario_hash"],
                "min_pu": solved.get("min_pu"),
                "losses_kw": solved.get("losses_kw"),
                "outcome": solved["outcome"],
                "violations": solved["violations"],
                "unknowns": solved["unknowns"],
            }
        )
        if len(case["trials"]) == 2:
            break
    if not case["trials"]:
        case["trial_note"] = f"No priced, compatible substitution available for {name}."
    return case


def validate_inputs(config, canonical):
    net = ElectricalNetwork.model_validate(canonical)
    spec = EngineeringSpecification.model_validate(config["requirements"])
    if (
        config["method"] != METHOD
        or config["engine"] != "pandapower"
        or config["algorithm"] != "nr"
        or Bounds.model_validate(config["bounds"]).points(net) != config["points"]
        or config["engine_version"] != pandapower.__version__
        or config["model_hash"] != net.compute_model_hash()
        or config["spec_hash"] != spec.compute_hash()
    ):
        raise ValueError("Stored study inputs or solver version changed. Start a new sweep.")
    return net, spec
