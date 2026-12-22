"""Normalized SQLAlchemy ORM models for CircuitProof."""

from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    firebase_uid: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True, nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(64), default="engineer", nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True, nullable=True)
    google_subject: Mapped[Optional[str]] = mapped_column(String(255), unique=True, index=True, nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), default="password", nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    password_salt: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PhoneOtpChallenge(Base):
    __tablename__ = "phone_otp_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    phone: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    owner_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    installation_type: Mapped[str] = mapped_column(String(128), default="industrial_manufacturing", nullable=False)
    standards_jurisdiction: Mapped[str] = mapped_column(String(128), default="IEC", nullable=False)
    frequency_hz: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    nominal_voltage_kv: Mapped[float] = mapped_column(Float, default=11.0, nullable=False)
    lv_voltage_kv: Mapped[float] = mapped_column(Float, default=0.415, nullable=False)
    active_architecture_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    active_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="draft", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    requirements: Mapped[list["EngineeringRequirementRecord"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    network_models: Mapped[list["NetworkModel"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    architectures: Mapped[list["ArchitectureCandidate"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

    messages: Mapped[list["ProjectMessage"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="ProjectMessage.created_at"
    )


class ProjectMessage(Base):
    __tablename__ = "project_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="messages")


class ProjectAttachment(Base):
    __tablename__ = "project_attachments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class EngineeringRequirementRecord(Base):
    __tablename__ = "engineering_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    source_mode: Mapped[str] = mapped_column(String(32), default="structured", nullable=False)  # structured | natural_language
    raw_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    specification_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_parameters_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    clarification_questions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)
    spec_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="requirements")


class NetworkModel(Base):
    __tablename__ = "network_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    architecture_type: Mapped[str] = mapped_column(String(64), default="custom", nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="network_models")
    versions: Mapped[list["NetworkModelVersion"]] = relationship(
        back_populates="network_model", cascade="all, delete-orphan"
    )


class NetworkModelVersion(Base):
    __tablename__ = "network_model_versions"
    __table_args__ = (
        UniqueConstraint("network_model_id", "version_number", name="uq_network_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    network_model_id: Mapped[str] = mapped_column(ForeignKey("network_models.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    model_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_temporary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    network_model: Mapped["NetworkModel"] = relationship(back_populates="versions")
    components: Mapped[list["ElectricalComponentRecord"]] = relationship(
        back_populates="model_version", cascade="all, delete-orphan"
    )


class ElectricalComponentRecord(Base):
    __tablename__ = "electrical_components"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    component_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    component_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    voltage_level_kv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    parameters_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    parameter_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    parameter_source: Mapped[str] = mapped_column(String(64), default="user", nullable=False)

    model_version: Mapped["NetworkModelVersion"] = relationship(back_populates="components")


class EquipmentCatalogItemRecord(Base):
    __tablename__ = "equipment_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    catalog_code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # transformer | cable | breaker | generator | capacitor | pv | bess
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(255), default="Illustrative Catalog", nullable=False)
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rated_capacity: Mapped[float] = mapped_column(Float, nullable=False)
    rated_capacity_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    voltage_rating_kv: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    specifications_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ArchitectureCandidate(Base):
    __tablename__ = "architecture_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    topology_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    feasibility_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    estimated_capex_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="architectures")


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    scenario_name: Mapped[str] = mapped_column(String(128), default="normal", nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # load_flow | short_circuit | voltage | contingency | opendss_cross_val | protection
    engine_name: Mapped[str] = mapped_column(String(64), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(64), nullable=False)
    solver_config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    input_model_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # converged | failed | unsupported | invalidated
    converged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    result: Mapped[Optional["SimulationResult"]] = relationship(
        back_populates="simulation_run", uselist=False, cascade="all, delete-orphan"
    )


class SimulationResult(Base):
    __tablename__ = "simulation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    simulation_run_id: Mapped[str] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"), unique=True, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    detailed_results_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    simulation_run: Mapped["SimulationRun"] = relationship(back_populates="result")


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    solver_name: Mapped[str] = mapped_column(String(64), default="pyomo+highs", nullable=False)
    objective_weights_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    objective_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    optimality_gap: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    best_architecture_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    ranked_candidates_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class VerificationRuleRecord(Base):
    __tablename__ = "verification_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    rule_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    standard_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    standard_clause: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    mathematical_condition: Mapped[str] = mapped_column(Text, nullable=False)
    required_inputs_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    implementation_status: Mapped[str] = mapped_column(String(32), default="implemented", nullable=False)


class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    requirement_id: Mapped[str] = mapped_column(String(128), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # PASS | FAIL | UNKNOWN | NOT_APPLICABLE | PENDING
    input_model_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    input_parameters_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    calculation_engine: Mapped[str] = mapped_column(String(64), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(64), nullable=False)
    solver_config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    calculated_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    units: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    acceptance_threshold: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tolerance: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    numerical_margin: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    limitations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class EvidencePackage(Base):
    __tablename__ = "evidence_packages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    package_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    summary_counts_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    package_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DependencyEdge(Base):
    __tablename__ = "dependency_edges"
    __table_args__ = (
        Index("ix_dep_project_source", "project_id", "source_node_id"),
        Index("ix_dep_project_target", "project_id", "target_node_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    source_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)


class RepairProposal(Base):
    __tablename__ = "repair_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    proposed_model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    violated_rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    target_component_id: Mapped[str] = mapped_column(String(128), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    engineering_reason: Mapped[str] = mapped_column(Text, nullable=False)
    cost_delta_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    revised_capex_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    verification_before_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    verification_after_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    simulation_delta_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False)  # proposed | accepted | rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ContingencyScenario(Base):
    __tablename__ = "contingency_scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(128), nullable=False)
    outage_element_type: Mapped[str] = mapped_column(String(64), nullable=False)
    outage_element_id: Mapped[str] = mapped_column(String(128), nullable=False)
    survived_critical_loads: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disconnected_loads_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    overloaded_elements_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    voltage_violations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    results_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ReportExport(Base):
    __tablename__ = "report_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("network_model_versions.id", ondelete="CASCADE"), nullable=False)
    report_format: Mapped[str] = mapped_column(String(16), nullable=False)  # pdf | json | csv
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    report_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[Optional[str]] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
