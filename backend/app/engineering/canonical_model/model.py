"""Canonical Electrical Network Model G = (V, E).

Separates electrical engineering parameters from display/UI coordinates.
Every engineering engine (pandapower, OpenDSS, Z3, Pyomo, ProofCheck, DAG)
operates on this single canonical representation.
"""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


CANONICAL_SCHEMA_VERSION = "1.0.0"


class ParameterSource(str, Enum):
    USER = "user"
    CATALOG = "catalog"
    ASSUMPTION = "assumption"
    CALCULATED = "calculated"
    AI_EXTRACTED = "ai_extracted"


class ValidationStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"
    UNVALIDATED = "unvalidated"


class ComponentType(str, Enum):
    BUS = "bus"
    GRID_SOURCE = "grid_source"
    GENERATOR = "generator"
    TRANSFORMER = "transformer"
    LINE = "line"
    CABLE = "cable"
    LOAD = "load"
    STATIC_GENERATOR = "static_generator"
    BATTERY_STORAGE = "battery_storage"
    SHUNT_CAPACITOR = "shunt_capacitor"
    SWITCH = "switch"
    CIRCUIT_BREAKER = "circuit_breaker"
    PROTECTION_RELAY = "protection_relay"


class DisplayMetadata(BaseModel):
    """Purely visual diagram properties, excluded from electrical model hash."""

    x: float = 0.0
    y: float = 0.0
    orientation: str = "horizontal"
    group_label: Optional[str] = None


class BaseComponent(BaseModel):
    """Base metadata shared across all canonical electrical components."""

    id: str = Field(..., min_length=1, max_length=128)
    name: str = Field(..., min_length=1, max_length=255)
    component_type: ComponentType
    voltage_level_kv: float = Field(..., gt=0)
    in_service: bool = True
    manufacturer: Optional[str] = None
    model_name: Optional[str] = None
    catalog_code: Optional[str] = None
    parameter_source: ParameterSource = ParameterSource.USER
    validation_status: ValidationStatus = ValidationStatus.UNVALIDATED
    last_modified_version: int = 1
    unit_cost_usd: Optional[float] = Field(default=None, ge=0)
    display: DisplayMetadata = Field(default_factory=DisplayMetadata)

    def engineering_dict(self) -> Dict[str, Any]:
        """Return only engineering-relevant fields (excluding display metadata)."""
        data = self.model_dump(mode="json", exclude={"display", "validation_status"})
        return data

    def parameter_hash(self) -> str:
        payload = json.dumps(self.engineering_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Bus(BaseComponent):
    component_type: Literal[ComponentType.BUS] = ComponentType.BUS
    bus_type: Literal["slack", "pv", "pq", "busbar", "sub_panel"] = "busbar"
    v_min_pu: float = Field(default=0.95, gt=0.5, lt=1.05)
    v_max_pu: float = Field(default=1.05, gt=0.95, lt=1.2)
    is_critical_bus: bool = False


class GridSource(BaseComponent):
    component_type: Literal[ComponentType.GRID_SOURCE] = ComponentType.GRID_SOURCE
    bus_id: str
    vm_pu: float = Field(default=1.0, gt=0.8, lt=1.2)
    va_degree: float = 0.0
    s_sc_max_mva: Optional[float] = Field(default=None, gt=0, description="Max 3-ph short-circuit level (MVA)")
    s_sc_min_mva: Optional[float] = Field(default=None, gt=0, description="Min 3-ph short-circuit level (MVA)")
    rx_max: Optional[float] = Field(default=None, gt=0, description="R/X ratio for max fault")
    rx_min: Optional[float] = Field(default=None, gt=0, description="R/X ratio for min fault")


class Generator(BaseComponent):
    component_type: Literal[ComponentType.GENERATOR] = ComponentType.GENERATOR
    bus_id: str
    gen_type: Literal["diesel", "synchronous", "gas"] = "diesel"
    p_mw: float = Field(..., ge=0)
    sn_mva: float = Field(..., gt=0)
    vm_pu: float = Field(default=1.0, gt=0.8, lt=1.2)
    cos_phi: float = Field(default=0.8, gt=0, le=1.0)
    xd_ss_pu: Optional[float] = Field(default=None, gt=0, description="Subtransient reactance (pu)")
    rd_ss_pu: Optional[float] = Field(default=None, ge=0)
    is_backup_only: bool = True
    slack: bool = False


class Transformer(BaseComponent):
    component_type: Literal[ComponentType.TRANSFORMER] = ComponentType.TRANSFORMER
    hv_bus_id: str
    lv_bus_id: str
    sn_mva: float = Field(..., gt=0, description="Rated apparent power (MVA)")
    vn_hv_kv: float = Field(..., gt=0)
    vn_lv_kv: float = Field(..., gt=0)
    vk_percent: float = Field(..., gt=0, lt=30, description="Short-circuit impedance (%)")
    vkr_percent: float = Field(..., ge=0, lt=20, description="Real part of short-circuit impedance (%)")
    pfe_kw: float = Field(default=0.0, ge=0, description="Iron/no-load losses (kW)")
    i0_percent: float = Field(default=0.1, ge=0, description="Open-loop current (%)")
    vector_group: Optional[str] = "Dyn11"
    cooling_type: Optional[str] = "ONAN"
    shift_degree: float = 0.0
    tap_pos: int = 0
    tap_min: int = -2
    tap_max: int = 2
    tap_step_percent: float = 2.5
    max_loading_percent: float = Field(default=80.0, gt=0, le=150.0)


class Cable(BaseComponent):
    component_type: Literal[ComponentType.CABLE] = ComponentType.CABLE
    from_bus_id: str
    to_bus_id: str
    length_km: float = Field(..., gt=0)
    r_ohm_per_km: float = Field(..., ge=0)
    x_ohm_per_km: float = Field(..., ge=0)
    c_nf_per_km: float = Field(default=0.0, ge=0)
    max_i_ka: float = Field(..., gt=0, description="Derated continuous current rating (kA)")
    cross_section_mm2: Optional[float] = Field(default=None, gt=0)
    conductor_material: Literal["Cu", "Al"] = "Cu"
    parallel_runs: int = Field(default=1, ge=1)
    derating_factor: float = Field(default=1.0, gt=0, le=1.2)
    installation_method: Optional[str] = None
    max_loading_percent: float = Field(default=80.0, gt=0, le=120.0)
    short_time_withstand_ka: Optional[float] = Field(default=None, gt=0)


class Line(BaseComponent):
    component_type: Literal[ComponentType.LINE] = ComponentType.LINE
    from_bus_id: str
    to_bus_id: str
    length_km: float = Field(..., gt=0)
    r_ohm_per_km: float = Field(..., ge=0)
    x_ohm_per_km: float = Field(..., ge=0)
    c_nf_per_km: float = Field(default=0.0, ge=0)
    max_i_ka: float = Field(..., gt=0)
    parallel_runs: int = Field(default=1, ge=1)
    max_loading_percent: float = Field(default=80.0, gt=0, le=120.0)


class Load(BaseComponent):
    component_type: Literal[ComponentType.LOAD] = ComponentType.LOAD
    bus_id: str
    p_mw: float = Field(..., ge=0)
    q_mvar: float = Field(default=0.0)
    power_factor: float = Field(default=0.85, gt=0, le=1.0)
    is_critical: bool = False
    demand_factor: float = Field(default=1.0, gt=0, le=1.5)
    load_group: str = "general"


class StaticGenerator(BaseComponent):
    panel_watts: Optional[int] = Field(default=None, gt=0)
    panel_count: Optional[int] = Field(default=None, gt=0)
    """Solar PV or inverter-based distributed generator."""

    component_type: Literal[ComponentType.STATIC_GENERATOR] = ComponentType.STATIC_GENERATOR
    bus_id: str
    p_mw: float = Field(..., ge=0)
    q_mvar: float = Field(default=0.0)
    sn_mva: float = Field(..., gt=0)
    source_kind: Literal["solar_pv", "wind", "inverter_gen"] = "solar_pv"
    k_short_circuit: Optional[float] = Field(default=1.2, gt=0, description="Fault current contribution multiplier")


class BatteryStorage(BaseComponent):
    storage_kind: Literal["lithium_ion", "flow_battery", "pumped_hydro", "flywheel"] = "lithium_ion"
    head_m: Optional[float] = Field(default=None, gt=0)
    round_trip_efficiency: float = Field(default=0.9, gt=0, le=1)
    component_type: Literal[ComponentType.BATTERY_STORAGE] = ComponentType.BATTERY_STORAGE
    bus_id: str
    p_mw: float = Field(default=0.0, description="Positive = discharging, Negative = charging")
    max_p_mw: float = Field(..., gt=0)
    min_p_mw: float = Field(...)
    max_e_mwh: float = Field(..., gt=0)
    soc_percent: float = Field(default=80.0, ge=0, le=100.0)
    sn_mva: float = Field(..., gt=0)


class ShuntCapacitor(BaseComponent):
    component_type: Literal[ComponentType.SHUNT_CAPACITOR] = ComponentType.SHUNT_CAPACITOR
    bus_id: str
    q_mvar: float = Field(..., gt=0, description="Rated reactive power (MVAr, capacitive)")
    p_mw: float = Field(default=0.0, ge=0, description="Dielectric losses (MW)")
    steps: int = Field(default=1, ge=1)
    step_active: int = Field(default=1, ge=0)


class Switch(BaseComponent):
    component_type: Literal[ComponentType.SWITCH] = ComponentType.SWITCH
    bus_id: str
    element_id: str
    element_type: Literal["bus", "line", "cable", "transformer"]
    closed: bool = True
    switch_type: Literal["CB", "LBS", "DS", "TIE"] = "LBS"


class CircuitBreaker(BaseComponent):
    component_type: Literal[ComponentType.CIRCUIT_BREAKER] = ComponentType.CIRCUIT_BREAKER
    bus_id: str
    protected_element_id: str
    rated_current_a: float = Field(..., gt=0)
    breaking_capacity_ka: float = Field(..., gt=0)
    making_capacity_ka: Optional[float] = Field(default=None, gt=0)
    closed: bool = True


class ProtectionRelay(BaseComponent):
    component_type: Literal[ComponentType.PROTECTION_RELAY] = ComponentType.PROTECTION_RELAY
    breaker_id: str
    protected_element_id: str
    upstream_relay_id: Optional[str] = None
    curve_type: Literal["IEC_SI", "IEC_VI", "IEC_EI", "IEEE_MI", "IEEE_VI", "IEEE_EI"] = "IEC_SI"
    pickup_current_a: float = Field(..., gt=0)
    tms: float = Field(..., gt=0.01, le=10.0, description="Time Multiplier Setting")
    instantaneous_pickup_a: Optional[float] = Field(default=None, gt=0)
    has_earth_fault: bool = True


class NetworkConnection(BaseModel):
    """Explicit directed/undirected topological edge in G = (V, E)."""

    id: str
    from_component_id: str
    to_component_id: str
    connection_type: Literal["bus_tie", "branch", "transformer", "attachment", "protection"] = "branch"


class ElectricalNetwork(BaseModel):
    """Canonical Electrical Network Model G = (V, E)."""

    schema_version: str = CANONICAL_SCHEMA_VERSION
    project_id: Optional[str] = None
    network_id: str
    name: str
    frequency_hz: float = Field(default=50.0, gt=0)
    sn_mva_base: float = Field(default=100.0, gt=0)
    architecture_type: str = "custom"
    version: int = 1

    buses: List[Bus] = Field(default_factory=list)
    grid_sources: List[GridSource] = Field(default_factory=list)
    generators: List[Generator] = Field(default_factory=list)
    transformers: List[Transformer] = Field(default_factory=list)
    cables: List[Cable] = Field(default_factory=list)
    lines: List[Line] = Field(default_factory=list)
    loads: List[Load] = Field(default_factory=list)
    static_generators: List[StaticGenerator] = Field(default_factory=list)
    battery_storages: List[BatteryStorage] = Field(default_factory=list)
    shunt_capacitors: List[ShuntCapacitor] = Field(default_factory=list)
    switches: List[Switch] = Field(default_factory=list)
    circuit_breakers: List[CircuitBreaker] = Field(default_factory=list)
    protection_relays: List[ProtectionRelay] = Field(default_factory=list)
    connections: List[NetworkConnection] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ensure_unique_ids(self) -> "ElectricalNetwork":
        all_ids = [c.id for c in self.all_components()]
        seen: set[str] = set()
        dupes: list[str] = []
        for cid in all_ids:
            if cid in seen:
                dupes.append(cid)
            seen.add(cid)
        if dupes:
            raise ValueError(f"Duplicate component IDs detected: {sorted(set(dupes))}")
        return self

    def all_components(self) -> List[BaseComponent]:
        return [
            *self.buses,
            *self.grid_sources,
            *self.generators,
            *self.transformers,
            *self.cables,
            *self.lines,
            *self.loads,
            *self.static_generators,
            *self.battery_storages,
            *self.shunt_capacitors,
            *self.switches,
            *self.circuit_breakers,
            *self.protection_relays,
        ]

    def component_map(self) -> Dict[str, BaseComponent]:
        return {c.id: c for c in self.all_components()}

    def compute_model_hash(self) -> str:
        """Compute deterministic SHA-256 hash of engineering parameters & topology."""
        payload = {
            "schema_version": self.schema_version,
            "frequency_hz": self.frequency_hz,
            "sn_mva_base": self.sn_mva_base,
            "architecture_type": self.architecture_type,
            "buses": [b.engineering_dict() for b in sorted(self.buses, key=lambda x: x.id)],
            "grid_sources": [g.engineering_dict() for g in sorted(self.grid_sources, key=lambda x: x.id)],
            "generators": [g.engineering_dict() for g in sorted(self.generators, key=lambda x: x.id)],
            "transformers": [t.engineering_dict() for t in sorted(self.transformers, key=lambda x: x.id)],
            "cables": [c.engineering_dict() for c in sorted(self.cables, key=lambda x: x.id)],
            "lines": [line.engineering_dict() for line in sorted(self.lines, key=lambda x: x.id)],
            "loads": [ld.engineering_dict() for ld in sorted(self.loads, key=lambda x: x.id)],
            "static_generators": [s.engineering_dict() for s in sorted(self.static_generators, key=lambda x: x.id)],
            "battery_storages": [b.engineering_dict() for b in sorted(self.battery_storages, key=lambda x: x.id)],
            "shunt_capacitors": [sc.engineering_dict() for sc in sorted(self.shunt_capacitors, key=lambda x: x.id)],
            "switches": [sw.engineering_dict() for sw in sorted(self.switches, key=lambda x: x.id)],
            "circuit_breakers": [cb.engineering_dict() for cb in sorted(self.circuit_breakers, key=lambda x: x.id)],
            "protection_relays": [pr.engineering_dict() for pr in sorted(self.protection_relays, key=lambda x: x.id)],
        }
        canonical_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    def export_json(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "model_hash": self.compute_model_hash(),
            "network": self.model_dump(mode="json"),
        }

    @classmethod
    def import_json(cls, data: Dict[str, Any]) -> "ElectricalNetwork":
        if "network" in data and isinstance(data["network"], dict):
            return cls.model_validate(data["network"])
        return cls.model_validate(data)
