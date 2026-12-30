"""Structured Engineering Specification schema & compiler validation."""

from __future__ import annotations

import hashlib
import json
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, model_validator

from app.engineering.requirements.unit_normalizer import (
    normalize_power_to_mw,
    normalize_voltage_to_kv,
    normalize_length_to_km,
)


class QuantityWithUnit(BaseModel):
    value: float
    unit: str


class LoadGroupSpec(BaseModel):
    name: str
    connected_power_kw: float = Field(..., gt=0)
    demand_factor: float = Field(default=0.85, gt=0, le=1.2)
    power_factor: float = Field(default=0.85, gt=0.1, le=1.0)
    is_critical: bool = False
    feeder_length_m: Optional[float] = Field(default=None, gt=0)


class ResourceOptions(BaseModel):
    wind_kw: Optional[float] = Field(default=None, gt=0)
    panel_watts: int = Field(default=550, ge=100, le=1000)
    storage_kind: Literal["lithium_ion", "flow_battery", "pumped_hydro", "flywheel"] = "lithium_ion"
    initial_soc: float = Field(default=80, ge=0, le=100)
    head_m: float = Field(default=100, gt=0, le=2000)


class SourceRequirements(ResourceOptions):
    utility_voltage_kv: Optional[float] = Field(default=None, gt=0)
    utility_sc_mva: Optional[float] = Field(default=None, gt=0)
    utility_rx_ratio: Optional[float] = Field(default=None, gt=0)
    backup_generator_required: bool = False
    generator_rating_kva: Optional[float] = Field(default=None, gt=0)
    generator_power_factor: float = Field(default=0.8, gt=0.5, le=1.0)
    solar_pv_kw: Optional[float] = Field(default=None, ge=0)
    bess_power_kw: Optional[float] = Field(default=None, ge=0)
    bess_energy_kwh: Optional[float] = Field(default=None, ge=0)


class TransformerRequirements(BaseModel):
    transformer_count: Optional[int] = Field(default=None, ge=1, le=6)
    selected_kva: Optional[int] = None
    permitted_ratings_kva: List[float] = Field(default_factory=lambda: [500, 1000, 1250, 1600, 2000, 2500])
    primary_voltage_kv: Optional[float] = Field(default=None, gt=0)
    secondary_voltage_kv: Optional[float] = Field(default=None, gt=0)
    impedance_percent: Optional[float] = Field(default=None, gt=0, lt=20)
    vector_group: Optional[str] = "Dyn11"
    cooling_type: Optional[str] = "ONAN"
    max_loading_percent: float = Field(default=80.0, gt=10, le=120)


class FeederRequirements(BaseModel):
    default_feeder_length_m: Optional[float] = Field(default=None, gt=0)
    conductor_material: Literal["Cu", "Al"] = "Cu"
    permitted_cross_sections_mm2: List[float] = Field(default_factory=lambda: [95, 120, 150, 185, 240, 300, 400])
    max_voltage_drop_percent: float = Field(default=5.0, gt=0.1, le=15.0)
    max_cable_loading_percent: float = Field(default=80.0, gt=10, le=100.0)
    ambient_temp_c: float = Field(default=35.0, ge=-10, le=65)
    installation_method: str = "cable_tray_perforated"
    derating_factor: float = Field(default=0.88, gt=0.2, le=1.2)


class ProtectionRequirements(BaseModel):
    overcurrent_protection_required: bool = True
    earth_fault_protection_required: bool = True
    backup_protection_required: bool = True
    coordination_time_margin_s: float = Field(default=0.30, ge=0.1, le=1.0)
    max_fault_current_ka: Optional[float] = Field(default=None, gt=0)


class ReliabilityRequirements(BaseModel):
    n_minus_1_required: bool = False
    critical_load_must_survive_n1: bool = True
    redundant_source_required: bool = False


class EconomicRequirements(BaseModel):
    max_budget_usd: Optional[float] = Field(default=None, gt=0)
    cost_priority: Literal["minimize_capex", "balanced", "minimize_losses", "maximize_reliability"] = "balanced"
    energy_cost_usd_per_kwh: float = Field(default=0.12, ge=0)


class ElectricalConstraints(BaseModel):
    v_min_pu: float = Field(default=0.95, gt=0.8, lt=1.0)
    v_max_pu: float = Field(default=1.05, gt=1.0, lt=1.15)
    max_transformer_loading_percent: float = Field(default=80.0, gt=10, le=120)
    max_cable_loading_percent: float = Field(default=80.0, gt=10, le=120)
    min_power_factor: float = Field(default=0.90, gt=0.5, le=1.0)
    max_losses_percent: Optional[float] = Field(default=5.0, gt=0, le=20.0)
    permitted_architectures: List[str] = Field(
        default_factory=lambda: [
            "radial",
            "single_bus",
            "dual_transformer",
            "main_tie_main",
            "double_bus",
            "generator_backed",
            "grid_plus_pv",
            "battery_supported",
        ]
    )


class EngineeringSpecification(BaseModel):
    """Canonical structured engineering requirements specification."""

    project_name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    installation_type: str = "industrial_manufacturing"
    standards_jurisdiction: str = "IEC"
    frequency_hz: float = Field(default=50.0, gt=0)

    # Normalized electrical load data
    total_connected_power_kw: Optional[float] = Field(default=None, gt=0)
    max_demand_kw: float = Field(..., gt=0)
    demand_factor: float = Field(default=0.85, gt=0, le=1.2)
    load_power_factor: float = Field(default=0.85, gt=0.1, le=1.0)
    critical_load_percent: float = Field(default=40.0, ge=0, le=100)
    load_growth_percent: float = Field(default=10.0, ge=0, le=100)
    load_groups: List[LoadGroupSpec] = Field(default_factory=list)

    # Voltage levels
    mv_voltage_kv: Optional[float] = Field(default=None, gt=0)
    lv_voltage_kv: float = Field(..., gt=0)

    sources: SourceRequirements = Field(default_factory=SourceRequirements)
    transformers: TransformerRequirements = Field(default_factory=TransformerRequirements)
    feeders: FeederRequirements = Field(default_factory=FeederRequirements)
    protection: ProtectionRequirements = Field(default_factory=ProtectionRequirements)
    reliability: ReliabilityRequirements = Field(default_factory=ReliabilityRequirements)
    economics: EconomicRequirements = Field(default_factory=EconomicRequirements)
    constraints: ElectricalConstraints = Field(default_factory=ElectricalConstraints)

    # Explicit metadata (never silently invented!)
    explicit_assumptions: List[str] = Field(default_factory=list)
    missing_parameters: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_logical_consistency(self) -> "EngineeringSpecification":
        if self.constraints.v_min_pu >= self.constraints.v_max_pu:
            raise ValueError("v_min_pu must be strictly less than v_max_pu.")
        if self.mv_voltage_kv is not None and self.mv_voltage_kv <= self.lv_voltage_kv:
            raise ValueError("mv_voltage_kv must be strictly greater than lv_voltage_kv.")
        return self

    def compute_hash(self) -> str:
        data = self.model_dump(mode="json", exclude={"clarification_questions"})
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


class RawRequirementInput(ResourceOptions):
    """Flexible user input allowing custom units before normalization."""

    project_name: str
    description: str = ""
    installation_type: str = "industrial_manufacturing"
    standards_jurisdiction: str = "IEC"
    frequency_hz: float = 50.0

    max_demand: QuantityWithUnit
    total_connected_power: Optional[QuantityWithUnit] = None
    demand_factor: Optional[float] = None
    load_power_factor: float = 0.85
    critical_load_percent: float = 0.0
    load_growth_percent: float = 0.0
    load_groups: List[LoadGroupSpec] = Field(default_factory=list)

    mv_voltage: Optional[QuantityWithUnit] = None
    lv_voltage: QuantityWithUnit

    utility_sc_mva: Optional[float] = None
    utility_rx_ratio: Optional[float] = None
    transformer_count: Optional[int] = None
    transformer_impedance_percent: Optional[float] = Field(default=None, ge=2, lt=20)
    transformer_group: Literal["Dyn11", "Dyn1", "Yyn0"] = "Dyn11"
    transformer_kva: Optional[Literal[500, 1000, 1250, 1600, 2000, 2500, 3150]] = None
    backup_generator_required: bool = False
    generator_rating_kva: Optional[float] = None
    solar_pv_kw: Optional[float] = None
    bess_power_kw: Optional[float] = None
    bess_energy_kwh: Optional[float] = None

    default_feeder_length: Optional[QuantityWithUnit] = None
    conductor_material: Literal["Cu", "Al"] = "Cu"
    derating_factor: Optional[float] = None

    n_minus_1_required: bool = False
    redundant_source_required: bool = False
    max_budget_usd: Optional[float] = None
    cost_priority: Literal["minimize_capex", "balanced", "minimize_losses", "maximize_reliability"] = "balanced"

    v_min_pu: float = 0.95
    v_max_pu: float = 1.05
    max_transformer_loading_percent: float = 80.0
    max_cable_loading_percent: float = 80.0
    min_power_factor: float = 0.90
    max_fault_current_ka: Optional[float] = None

    apply_explicit_assumptions: bool = True


def compile_requirements(raw: RawRequirementInput) -> EngineeringSpecification:
    """Compile and normalize raw inputs into an EngineeringSpecification.

    Never silently invents missing critical parameters: either flags them in
    `missing_parameters` + `clarification_questions`, or applies explicitly
    documented engineering assumptions when `apply_explicit_assumptions=True`.
    """
    assumptions: List[str] = []
    missing: List[str] = []
    questions: List[str] = []

    max_demand_kw = normalize_power_to_mw(raw.max_demand.value, raw.max_demand.unit) * 1000.0
    lv_kv = normalize_voltage_to_kv(raw.lv_voltage.value, raw.lv_voltage.unit)

    mv_kv: Optional[float] = None
    if raw.mv_voltage is not None:
        mv_kv = normalize_voltage_to_kv(raw.mv_voltage.value, raw.mv_voltage.unit)
    else:
        missing.append("mv_voltage_kv")
        questions.append("What is the medium-voltage utility supply voltage (e.g., 11 kV, 20 kV, 33 kV)?")
        if raw.apply_explicit_assumptions:
            mv_kv = 11.0
            assumptions.append("ASSUMPTION: Utility MV supply voltage assumed as 11.0 kV (3-phase).")

    demand_factor = raw.demand_factor
    if demand_factor is None:
        demand_factor = 0.85
        assumptions.append("ASSUMPTION: Demand factor assumed as 0.85.")

    connected_kw: Optional[float] = None
    if raw.total_connected_power is not None:
        connected_kw = normalize_power_to_mw(raw.total_connected_power.value, raw.total_connected_power.unit) * 1000.0
    else:
        connected_kw = round(max_demand_kw / demand_factor, 2)
        assumptions.append(
            f"ASSUMPTION: Total connected load derived from max demand / demand factor = {connected_kw} kW."
        )

    utility_sc_mva = raw.utility_sc_mva
    utility_rx = raw.utility_rx_ratio
    if utility_sc_mva is None:
        missing.append("utility_sc_mva")
        questions.append("What is the utility point-of-common-coupling short-circuit level (MVA or kA)?")
    if utility_rx is None:
        missing.append("utility_rx_ratio")
        if utility_sc_mva is not None:
            utility_rx = 0.1
            assumptions.append("ASSUMPTION: Utility source R/X ratio assumed as 0.1 for MV grid.")

    tx_z = raw.transformer_impedance_percent
    if tx_z is None:
        missing.append("transformer_impedance_percent")
        if raw.apply_explicit_assumptions:
            tx_z = 6.0
            assumptions.append("ASSUMPTION: Distribution transformer impedance assumed as 6.0% (typical MV/LV oil-immersed).")

    feeder_len_m: Optional[float] = None
    if raw.default_feeder_length is not None:
        feeder_len_m = normalize_length_to_km(raw.default_feeder_length.value, raw.default_feeder_length.unit) * 1000.0
    else:
        missing.append("default_feeder_length_m")
        questions.append("What are the representative feeder cable lengths (meters) from main LV switchboard to load groups?")
        if raw.apply_explicit_assumptions:
            feeder_len_m = 120.0
            assumptions.append("ASSUMPTION: Representative industrial feeder length assumed as 120 m.")

    derating = raw.derating_factor
    if derating is None:
        missing.append("derating_factor")
        if raw.apply_explicit_assumptions:
            derating = 0.88
            assumptions.append("ASSUMPTION: Cable installation derating factor assumed as 0.88 (35°C ambient, perforated tray).")

    return EngineeringSpecification(
        project_name=raw.project_name,
        description=raw.description,
        installation_type=raw.installation_type,
        standards_jurisdiction=raw.standards_jurisdiction,
        frequency_hz=raw.frequency_hz,
        total_connected_power_kw=connected_kw,
        max_demand_kw=max_demand_kw,
        demand_factor=demand_factor,
        load_power_factor=raw.load_power_factor,
        critical_load_percent=raw.critical_load_percent,
        load_growth_percent=raw.load_growth_percent,
        load_groups=raw.load_groups,
        mv_voltage_kv=mv_kv,
        lv_voltage_kv=lv_kv,
        sources=SourceRequirements(
            wind_kw=raw.wind_kw, panel_watts=raw.panel_watts, storage_kind=raw.storage_kind,
            initial_soc=raw.initial_soc, head_m=raw.head_m,
            utility_voltage_kv=mv_kv,
            utility_sc_mva=utility_sc_mva,
            utility_rx_ratio=utility_rx,
            backup_generator_required=raw.backup_generator_required,
            generator_rating_kva=raw.generator_rating_kva,
            solar_pv_kw=raw.solar_pv_kw,
            bess_power_kw=raw.bess_power_kw,
            bess_energy_kwh=raw.bess_energy_kwh,
        ),
        transformers=TransformerRequirements(
            transformer_count=raw.transformer_count,
            selected_kva=raw.transformer_kva, vector_group=raw.transformer_group,
            primary_voltage_kv=mv_kv,
            secondary_voltage_kv=lv_kv,
            impedance_percent=tx_z,
            max_loading_percent=raw.max_transformer_loading_percent,
        ),
        feeders=FeederRequirements(
            default_feeder_length_m=feeder_len_m,
            conductor_material=raw.conductor_material,
            max_cable_loading_percent=raw.max_cable_loading_percent,
            derating_factor=derating or 0.88,
        ),
        protection=ProtectionRequirements(
            max_fault_current_ka=raw.max_fault_current_ka,
        ),
        reliability=ReliabilityRequirements(
            n_minus_1_required=raw.n_minus_1_required,
            redundant_source_required=raw.redundant_source_required or raw.backup_generator_required,
        ),
        economics=EconomicRequirements(
            max_budget_usd=raw.max_budget_usd,
            cost_priority=raw.cost_priority,
        ),
        constraints=ElectricalConstraints(
            v_min_pu=raw.v_min_pu,
            v_max_pu=raw.v_max_pu,
            max_transformer_loading_percent=raw.max_transformer_loading_percent,
            max_cable_loading_percent=raw.max_cable_loading_percent,
            min_power_factor=raw.min_power_factor,
        ),
        explicit_assumptions=assumptions,
        missing_parameters=missing,
        clarification_questions=questions,
    )
