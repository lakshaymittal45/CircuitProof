"""Dependency-Aware Verification Directed Acyclic Graph (DAG).

Tracks fine-grained parameter-to-calculation-to-evidence dependencies so that
editing a component invalidates ONLY affected downstream simulations and
verification records while preserving independent valid evidence.
"""

from __future__ import annotations

from typing import List, Set
import networkx as nx
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork


class DependencyEdgeSchema(BaseModel):
    source_node_id: str
    source_node_type: str
    source_hash: str
    target_node_id: str
    target_node_type: str
    relationship_type: str


class InvalidationDiff(BaseModel):
    changed_component_ids: List[str] = Field(default_factory=list)
    added_component_ids: List[str] = Field(default_factory=list)
    removed_component_ids: List[str] = Field(default_factory=list)
    invalidated_analyses: List[str] = Field(default_factory=list)
    preserved_analyses: List[str] = Field(default_factory=list)
    invalidated_rule_codes: List[str] = Field(default_factory=list)
    preserved_rule_codes: List[str] = Field(default_factory=list)
    edges: List[DependencyEdgeSchema] = Field(default_factory=list)


ALL_ANALYSES = ["topology_check", "load_flow", "short_circuit", "protection", "contingency", "economics"]
ALL_RULES = [
    "NET-001", "NET-002", "NET-003",
    "LF-001", "LF-002", "LF-003", "LF-004", "LF-005", "LF-006", "LF-007",
    "SC-001", "PROT-001", "CONT-001", "ECON-001",
]


def build_dependency_dag(network: ElectricalNetwork) -> nx.DiGraph:
    """Construct the fine-grained DAG from canonical components -> analyses -> verification rules."""
    g = nx.DiGraph()
    comp_hashes = {c.id: c.parameter_hash() for c in network.all_components()}

    for c in network.all_components():
        g.add_node(f"comp:{c.id}", node_type="component", comp_type=c.component_type.value, hash=comp_hashes[c.id])

    for a in ALL_ANALYSES:
        g.add_node(f"analysis:{a}", node_type="analysis")
    for r in ALL_RULES:
        g.add_node(f"rule:{r}", node_type="rule")

    # Component -> Analysis edges (fine-grained domain physics!)
    for b in network.buses:
        g.add_edge(f"comp:{b.id}", "analysis:topology_check", rel="defines_node")
        g.add_edge(f"comp:{b.id}", "analysis:load_flow", rel="defines_voltage_base")
        g.add_edge(f"comp:{b.id}", "analysis:short_circuit", rel="defines_fault_bus")
        g.add_edge(f"comp:{b.id}", "analysis:contingency", rel="defines_topology")

    for gs in network.grid_sources:
        g.add_edge(f"comp:{gs.id}", "analysis:topology_check", rel="source_node")
        g.add_edge(f"comp:{gs.id}", "analysis:load_flow", rel="slack_voltage")
        g.add_edge(f"comp:{gs.id}", "analysis:short_circuit", rel="source_fault_mva")
        g.add_edge(f"comp:{gs.id}", "analysis:contingency", rel="source_availability")

    for tx in network.transformers:
        g.add_edge(f"comp:{tx.id}", "analysis:topology_check", rel="connects_buses")
        g.add_edge(f"comp:{tx.id}", "analysis:load_flow", rel="tx_impedance_rating")
        g.add_edge(f"comp:{tx.id}", "analysis:short_circuit", rel="tx_sc_impedance")
        g.add_edge(f"comp:{tx.id}", "analysis:contingency", rel="tx_redundancy")
        g.add_edge(f"comp:{tx.id}", "analysis:economics", rel="equipment_cost")

    for c in [*network.cables, *network.lines]:
        g.add_edge(f"comp:{c.id}", "analysis:topology_check", rel="connects_buses")
        g.add_edge(f"comp:{c.id}", "analysis:load_flow", rel="branch_impedance")
        g.add_edge(f"comp:{c.id}", "analysis:short_circuit", rel="branch_sc_impedance")
        g.add_edge(f"comp:{c.id}", "analysis:contingency", rel="feeder_path")
        g.add_edge(f"comp:{c.id}", "analysis:economics", rel="equipment_cost")

    for ld in network.loads:
        g.add_edge(f"comp:{ld.id}", "analysis:topology_check", rel="energized_load")
        g.add_edge(f"comp:{ld.id}", "analysis:load_flow", rel="demand_pq")
        g.add_edge(f"comp:{ld.id}", "analysis:contingency", rel="critical_demand")

    for gen in [*network.generators, *network.static_generators, *network.battery_storages]:
        g.add_edge(f"comp:{gen.id}", "analysis:load_flow", rel="generation_dispatch")
        g.add_edge(f"comp:{gen.id}", "analysis:short_circuit", rel="gen_fault_contribution")
        g.add_edge(f"comp:{gen.id}", "analysis:contingency", rel="backup_generation")
        g.add_edge(f"comp:{gen.id}", "analysis:economics", rel="equipment_cost")

    for cap in network.shunt_capacitors:
        g.add_edge(f"comp:{cap.id}", "analysis:load_flow", rel="reactive_compensation")
        g.add_edge(f"comp:{cap.id}", "analysis:economics", rel="equipment_cost")

    for switch in network.switches:
        for analysis in ("topology_check", "load_flow", "short_circuit", "contingency"):
            g.add_edge(f"comp:{switch.id}", f"analysis:{analysis}", rel="switch_position")
    for cap in network.shunt_capacitors:
        g.add_edge(f"comp:{cap.id}", "analysis:contingency", rel="reactive_compensation")

    for cb in network.circuit_breakers:
        # Editing a breaker breaking_capacity_ka affects SC-001 & NET-003 & economics, NOT load flow!
        g.add_edge(f"comp:{cb.id}", "analysis:short_circuit", rel="breaker_duty_rating")
        g.add_edge(f"comp:{cb.id}", "analysis:topology_check", rel="breaker_voltage_compat")
        g.add_edge(f"comp:{cb.id}", "analysis:economics", rel="equipment_cost")

    for rel in network.protection_relays:
        # Editing a relay TMS or pickup affects ONLY protection coordination, NOT load flow or short-circuit!
        g.add_edge(f"comp:{rel.id}", "analysis:protection", rel="relay_setting")

    # Analysis -> Analysis & Verification Rules
    g.add_edge("analysis:topology_check", "rule:NET-001", rel="verifies")
    g.add_edge("analysis:topology_check", "rule:NET-002", rel="verifies")
    g.add_edge("analysis:topology_check", "rule:NET-003", rel="verifies")

    for lf_rule in ["LF-001", "LF-002", "LF-003", "LF-004", "LF-005", "LF-006", "LF-007"]:
        g.add_edge("analysis:load_flow", f"rule:{lf_rule}", rel="verifies")

    g.add_edge("analysis:short_circuit", "analysis:protection", rel="provides_fault_currents")
    g.add_edge("analysis:short_circuit", "rule:SC-001", rel="verifies")
    g.add_edge("analysis:protection", "rule:PROT-001", rel="verifies")
    g.add_edge("analysis:contingency", "rule:CONT-001", rel="verifies")
    g.add_edge("analysis:economics", "rule:ECON-001", rel="verifies")

    return g


def compute_invalidation_diff(
    previous_network: ElectricalNetwork,
    updated_network: ElectricalNetwork,
) -> InvalidationDiff:
    """Compare two network versions and compute exact downstream invalidation set."""
    old_map = {c.id: c.parameter_hash() for c in previous_network.all_components()}
    new_map = {c.id: c.parameter_hash() for c in updated_network.all_components()}

    changed = sorted([cid for cid in old_map.keys() & new_map.keys() if old_map[cid] != new_map[cid]])
    added = sorted(list(new_map.keys() - old_map.keys()))
    removed = sorted(list(old_map.keys() - new_map.keys()))

    dag = build_dependency_dag(updated_network)
    old_dag = build_dependency_dag(previous_network)

    affected_nodes: Set[str] = set()
    for cid in changed + added:
        node = f"comp:{cid}"
        if node in dag:
            affected_nodes.update(nx.descendants(dag, node))
    for cid in removed:
        node = f"comp:{cid}"
        if node in old_dag:
            affected_nodes.update(nx.descendants(old_dag, node))

    old_breakers = {b.id: b for b in previous_network.circuit_breakers}
    new_breakers = {b.id: b for b in updated_network.circuit_breakers}
    for cid in old_breakers.keys() | new_breakers.keys():
        old, new = old_breakers.get(cid), new_breakers.get(cid)
        if not old or not new or any(getattr(old, k) != getattr(new, k)
                                     for k in ("closed", "in_service", "protected_element_id", "bus_id")):
            for analysis in ("analysis:load_flow", "analysis:contingency"):
                affected_nodes.add(analysis)
                affected_nodes.update(nx.descendants(dag, analysis))
    if (previous_network.frequency_hz, previous_network.sn_mva_base) != (
            updated_network.frequency_hz, updated_network.sn_mva_base):
        affected_nodes.update(dag.nodes)
    inv_analyses = sorted([n.split(":", 1)[1] for n in affected_nodes if n.startswith("analysis:")])
    pres_analyses = sorted([a for a in ALL_ANALYSES if a not in inv_analyses])
    inv_rules = sorted([n.split(":", 1)[1] for n in affected_nodes if n.startswith("rule:")])
    pres_rules = sorted([r for r in ALL_RULES if r not in inv_rules])

    edges: List[DependencyEdgeSchema] = []
    for u, v, data in dag.edges(data=True):
        u_type = dag.nodes[u].get("node_type", "unknown")
        v_type = dag.nodes[v].get("node_type", "unknown")
        edges.append(
            DependencyEdgeSchema(
                source_node_id=u,
                source_node_type=u_type,
                source_hash=dag.nodes[u].get("hash", updated_network.compute_model_hash()[:16]),
                target_node_id=v,
                target_node_type=v_type,
                relationship_type=data.get("rel", "depends_on"),
            )
        )

    return InvalidationDiff(
        changed_component_ids=changed,
        added_component_ids=added,
        removed_component_ids=removed,
        invalidated_analyses=inv_analyses,
        preserved_analyses=pres_analyses,
        invalidated_rule_codes=inv_rules,
        preserved_rule_codes=pres_rules,
        edges=edges,
    )
