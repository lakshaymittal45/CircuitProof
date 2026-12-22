"""Schemas for API requests and responses."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.engineering.optimization.optimizer import OptimizationWeights
from app.engineering.requirements.spec import EngineeringSpecification, RawRequirementInput


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    installation_type: str = "industrial_manufacturing"
    standards_jurisdiction: str = "IEC"
    frequency_hz: float = Field(default=50.0, gt=0)
    nominal_voltage_kv: float = Field(default=11.0, gt=0)
    lv_voltage_kv: float = Field(default=0.415, gt=0)


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class NLInterpretRequest(BaseModel):
    prompt: str = Field(..., min_length=5)
    apply_explicit_assumptions: bool = True
    save_to_project: bool = True


class GenerateArchitecturesRequest(BaseModel):
    requested_topologies: Optional[List[str]] = None


class OptimizeProjectRequest(BaseModel):
    weights: Optional[OptimizationWeights] = None


class NetworkUpdateRequest(BaseModel):
    network: Dict[str, Any]
    change_summary: str = "Manual network parameter update"


class ReportExportRequest(BaseModel):
    report_format: str = Field(
        default="pdf",
        pattern="^(pdf|json|csv|docx|xlsx|matlab|opendss|hypersim|simulink)$",
    )
    architecture_id: Optional[str] = None


class ScenarioRunRequest(BaseModel):
    scenario_keys: Optional[List[str]] = None


class CustomCatalogItemRequest(BaseModel):
    catalog_code: str = Field(..., min_length=2, max_length=128)
    category: str
    name: str
    manufacturer: str = "User Custom Equipment"
    rated_capacity: float = Field(..., gt=0)
    rated_capacity_unit: str
    voltage_rating_kv: float = Field(..., gt=0)
    unit_cost_usd: float = Field(..., ge=0)
    specifications: Dict[str, Any]


class SaveStructuredRequirementsRequest(BaseModel):
    raw_input: Optional[RawRequirementInput] = None
    specification: Optional[EngineeringSpecification] = None
