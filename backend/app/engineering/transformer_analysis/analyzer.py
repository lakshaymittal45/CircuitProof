"""Transformer utilization & parallel operation compatibility analysis."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple
from pydantic import BaseModel, Field

from app.engineering.canonical_model.model import ElectricalNetwork, Transformer
from app.engineering.load_flow.solver import LoadFlowOutput, TransformerLoadingResult


class ParallelGroupCompatibility(BaseModel):
    hv_bus_id: str
    lv_bus_id: str
    transformer_ids: List[str]
    compatible: bool
    issues: List[str] = Field(default_factory=list)


class TransformerAnalysisReport(BaseModel):
    transformers: List[TransformerLoadingResult] = Field(default_factory=list)
    overloaded_ids: List[str] = Field(default_factory=list)
    parallel_groups: List[ParallelGroupCompatibility] = Field(default_factory=list)
    all_parallel_compatible: bool = True


def analyze_transformers(network: ElectricalNetwork, lf: LoadFlowOutput) -> TransformerAnalysisReport:
    """Evaluate transformer loading and check parallel-operation compatibility."""
    groups: Dict[Tuple[str, str], List[Transformer]] = defaultdict(list)
    for tx in network.transformers:
        if tx.in_service:
            groups[(tx.hv_bus_id, tx.lv_bus_id)].append(tx)

    parallel_checks: List[ParallelGroupCompatibility] = []
    all_compat = True

    for (hv, lv), txs in groups.items():
        if len(txs) < 2:
            continue
        issues: List[str] = []
        ref = txs[0]
        for other in txs[1:]:
            if abs(other.vn_hv_kv - ref.vn_hv_kv) > 1e-3 or abs(other.vn_lv_kv - ref.vn_lv_kv) > 1e-3:
                issues.append(f"{other.id} turns ratio ({other.vn_hv_kv}/{other.vn_lv_kv} kV) differs from {ref.id}.")
            if ref.vector_group and other.vector_group and ref.vector_group != other.vector_group:
                issues.append(f"{other.id} vector group ({other.vector_group}) != {ref.vector_group}.")
            if abs(other.shift_degree - ref.shift_degree) > 1e-3:
                issues.append(f"{other.id} phase shift ({other.shift_degree}°) != {ref.shift_degree}°.")
            # Impedance tolerance within 10% for balanced load sharing
            if abs(other.vk_percent - ref.vk_percent) / max(ref.vk_percent, 1e-6) > 0.10:
                issues.append(f"{other.id} vk_percent ({other.vk_percent}%) differs by >10% from {ref.id} ({ref.vk_percent}%).")
            ratio = max(other.sn_mva, ref.sn_mva) / max(min(other.sn_mva, ref.sn_mva), 1e-6)
            if ratio > 3.0:
                issues.append(f"Rating ratio between {other.id} and {ref.id} exceeds 3:1 ({ratio:.2f}:1).")

        compat = len(issues) == 0
        if not compat:
            all_compat = False
        parallel_checks.append(
            ParallelGroupCompatibility(
                hv_bus_id=hv,
                lv_bus_id=lv,
                transformer_ids=[t.id for t in txs],
                compatible=compat,
                issues=issues,
            )
        )

    return TransformerAnalysisReport(
        transformers=lf.transformer_loadings,
        overloaded_ids=[t.transformer_id for t in lf.transformer_loadings if t.overloaded],
        parallel_groups=parallel_checks,
        all_parallel_compatible=all_compat,
    )
