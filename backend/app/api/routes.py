"""FastAPI endpoints for CircuitProof."""

from __future__ import annotations

import hashlib
import secrets
import time
import pandapower
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Request, Query, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.gemini_client.interpreter import (
    explain_engineering_summary,
    interpret_natural_language_requirements,
)
from app.core.config import get_settings
from app.core.auth import current_user
from app.database.session import get_db
from app.engineering.architecture_generation.generator import (
    GeneratedArchitecture,
    generate_candidate_architectures,
)
from app.engineering.adversary import Bounds, sample_with_trials, evaluate, manifest, METHOD
from app.engineering.design_changes import propose, changes
from app.engineering.benchmarks_loader import BENCHMARK_CATALOG, load_ieee_benchmark
from app.engineering.cable_analysis.analyzer import analyze_cables, calculate_capacitor_compensation
from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.contingency.analyzer import run_n_minus_1_contingency
from app.engineering.dependency_tracking.dag import build_dependency_dag, compute_invalidation_diff
from app.engineering.load_flow.solver import run_load_flow
from app.engineering.network_validation.validator import validate_network
from app.engineering.opendss_adapter.adapter import (
    generate_opendss_script,
    run_opendss_cross_validation,
)
from app.engineering.optimization.optimizer import run_design_optimization
from app.engineering.protection.coordinator import analyze_protection_coordination
from app.engineering.repair.engine import generate_repair_proposals
from app.engineering.reporting.exporter import (
    build_json_evidence_package,
    export_verification_csv,
    generate_docx_report,
    generate_matlab_adapter,
    generate_pdf_report,
    generate_xlsx_evidence,
)
from app.engineering.requirements.spec import (
    EngineeringSpecification,
    QuantityWithUnit,
    RawRequirementInput,
    compile_requirements,
)
from app.engineering.scenarios.daily import run_day
from app.engineering.scenarios.simulator import run_operating_scenarios
from app.engineering.short_circuit.calculator import run_short_circuit
from app.engineering.transformer_analysis.analyzer import analyze_transformers
from app.engineering.verification.proofcheck import VerificationStatus, run_proofcheck
from app.engineering.voltage_analysis.analyzer import analyze_voltage_profile
from app.models.db_models import (
    ArchitectureCandidate,
    AuditLog,
    ContingencyScenario,
    DependencyEdge,
    ElectricalComponentRecord,
    EngineeringRequirementRecord,
    EquipmentCatalogItemRecord,
    EvidencePackage,
    NetworkModel,
    NetworkModelVersion,
    OptimizationRun,
    Project,
    RepairProposal,
    ReportExport,
    SimulationResult,
    SimulationRun,
    VerificationRecord,
    ProjectMessage,
    ProjectAttachment,
    User,
)
from app.schemas.api_schemas import (
    CustomCatalogItemRequest,
    GenerateArchitecturesRequest,
    NetworkUpdateRequest,
    NLInterpretRequest,
    OptimizeProjectRequest,
    ProjectCreateRequest,
    ProjectUpdateRequest,
    ReportExportRequest,
    SaveStructuredRequirementsRequest,
    ScenarioRunRequest,
)
from app.services.challenge_service import run_sweep, source
from app.services.catalog_service import STANDARDS_REGISTRY


def _owned_project_path(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_id = request.path_params.get("project_id")
    if project_id:
        _assert_project_access(_get_project_or_404(db, project_id), user)


router = APIRouter(prefix="/api", dependencies=[Depends(_owned_project_path)])
auth_router = APIRouter(prefix="/api/auth")


@router.post("/projects/{project_id}/uploads", status_code=201)
async def upload_project_file(project_id: str, file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = _get_project_or_404(db, project_id)
    _assert_project_access(project, user)
    allowed = {".pdf", ".png", ".jpg", ".jpeg", ".svg", ".dxf", ".csv", ".xlsx"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=415, detail="Supported uploads: PDF, PNG/JPEG, SVG, DXF, CSV, and XLSX.")
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    if not content or len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File is empty or exceeds the upload size limit.")
    root = Path(settings.upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    stored_name = f"{secrets.token_hex(20)}{suffix}"
    target = root / stored_name
    target.write_bytes(content)
    record = ProjectAttachment(project_id=project_id, original_name=Path(file.filename or "upload").name[:255], stored_name=stored_name, media_type=file.content_type or "application/octet-stream", size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), status="uploaded")
    db.add(record)
    _log_audit(db, project_id, "upload_file", "attachment", record.id, {"size_bytes": len(content), "extension": suffix})
    db.commit()
    return {"id": record.id, "name": record.original_name, "size_bytes": record.size_bytes, "sha256": record.sha256, "status": record.status, "analysis_status": "pending human review"}


@router.get("/projects/{project_id}/uploads")
def list_project_uploads(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = _get_project_or_404(db, project_id)
    _assert_project_access(project, user)
    files = db.query(ProjectAttachment).filter(ProjectAttachment.project_id == project_id).order_by(ProjectAttachment.created_at.desc()).all()
    return [{"id": item.id, "name": item.original_name, "media_type": item.media_type, "size_bytes": item.size_bytes, "sha256": item.sha256, "status": item.status, "created_at": item.created_at.isoformat()} for item in files]


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)


def _serialize_user(user: User) -> Dict[str, Any]:
    return {
        "id": user.id,
        "firebase_uid": user.firebase_uid,
        "email": user.email,
        "phone": user.phone,
        "full_name": user.full_name,
        "role": user.role,
        "auth_provider": user.auth_provider,
        "avatar_url": user.avatar_url,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


@auth_router.get("/config")
def auth_config():
    settings = get_settings()
    credential_path = Path(settings.firebase_service_account_path).expanduser()
    return {
        "firebase_configured": settings.firebase_project_id == "circuitproof",
        "firebase_project_id": settings.firebase_project_id or None,
        "firebase_admin_configured": bool(
            settings.firebase_project_id == "circuitproof"
            and credential_path.is_absolute()
            and credential_path.is_file()
        ),
    }


@auth_router.post("/session")
def firebase_session(user: User = Depends(current_user)):
    return {"user": _serialize_user(user)}


@auth_router.get("/me")
def firebase_me(user: User = Depends(current_user)):
    return {"user": _serialize_user(user)}


@auth_router.patch("/profile")
def update_profile(payload: ProfileUpdateRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    user.full_name = payload.full_name.strip()
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}


@auth_router.post("/logout")
def firebase_logout(user: User = Depends(current_user)):
    return {"status": "ok", "firebase_uid": user.firebase_uid}

REPORTS_DIR = Path("reports_output")


def _log_audit(
    db: Session,
    project_id: Optional[str],
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[Dict[str, Any]] = None,
    actor: str = "engineer",
) -> None:
    db.add(
        AuditLog(
            project_id=project_id,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details or {},
        )
    )


def _get_project_or_404(db: Session, project_id: str) -> Project:
    proj = db.query(Project).filter(Project.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found.")
    return proj


def _assert_project_access(project: Project, user: User) -> None:
    if project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")


def _get_latest_spec(db: Session, project_id: str) -> EngineeringSpecification:
    rec = (
        db.query(EngineeringRequirementRecord)
        .filter(EngineeringRequirementRecord.project_id == project_id)
        .order_by(EngineeringRequirementRecord.version.desc())
        .first()
    )
    if not rec:
        raise HTTPException(status_code=400, detail="No engineering requirements defined for this project.")
    return EngineeringSpecification.model_validate(rec.specification_json)


def _persist_network_version(
    db: Session,
    net_model: NetworkModel,
    canonical: ElectricalNetwork,
    change_summary: str,
    parent_version_id: Optional[str] = None,
    is_temporary: bool = False,
) -> NetworkModelVersion:
    latest = (
        db.query(NetworkModelVersion)
        .filter(NetworkModelVersion.network_model_id == net_model.id)
        .order_by(NetworkModelVersion.version_number.desc())
        .first()
    )
    next_ver = (latest.version_number + 1) if latest else 1
    canonical.version = next_ver
    model_hash = canonical.compute_model_hash()

    ver = NetworkModelVersion(
        network_model_id=net_model.id,
        parent_version_id=parent_version_id or (latest.id if latest else None),
        version_number=next_ver,
        schema_version=canonical.schema_version,
        model_hash=model_hash,
        canonical_json=canonical.model_dump(mode="json"),
        change_summary=change_summary,
        is_temporary=is_temporary,
    )
    db.add(ver)
    db.flush()

    for comp in canonical.all_components():
        db.add(
            ElectricalComponentRecord(
                model_version_id=ver.id,
                component_id=comp.id,
                name=comp.name,
                component_type=comp.component_type.value,
                voltage_level_kv=comp.voltage_level_kv,
                parameters_json=comp.engineering_dict(),
                parameter_hash=comp.parameter_hash(),
                parameter_source=comp.parameter_source.value,
            )
        )

    if not is_temporary:
        net_model.current_version = next_ver
    return ver


def _get_arch_and_network(db: Session, architecture_id: str, user: User | None = None) -> tuple[ArchitectureCandidate, NetworkModelVersion, ElectricalNetwork]:
    arch = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.id == architecture_id).first()
    if not arch:
        raise HTTPException(status_code=404, detail=f"Architecture '{architecture_id}' not found.")
    ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == arch.model_version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Associated network model version not found.")
    if user is not None:
        _assert_project_access(_get_project_or_404(db, arch.project_id), user)
    return arch, ver, ElectricalNetwork.model_validate(ver.canonical_json)


def _check_arch_access(db: Session, architecture_id: str, user: User) -> tuple[ArchitectureCandidate, NetworkModelVersion, ElectricalNetwork]:
    arch, ver, network = _get_arch_and_network(db, architecture_id)
    _assert_project_access(_get_project_or_404(db, arch.project_id), user)
    return arch, ver, network


def _persist_simulation(
    db: Session,
    project_id: str,
    model_version_id: str,
    model_hash: str,
    analysis_type: str,
    engine_name: str,
    engine_version: str,
    status_str: str,
    converged: bool,
    exec_ms: float,
    summary: Dict[str, Any],
    detailed: Dict[str, Any],
    assumptions: List[str],
    limitations: List[str],
    error_message: Optional[str] = None,
    scenario_name: str = "normal",
) -> SimulationRun:
    run = SimulationRun(
        project_id=project_id,
        model_version_id=model_version_id,
        scenario_name=scenario_name,
        analysis_type=analysis_type,
        engine_name=engine_name,
        engine_version=engine_version,
        input_model_hash=model_hash,
        status=status_str,
        converged=converged,
        execution_time_ms=exec_ms,
        error_message=error_message,
    )
    db.add(run)
    db.flush()
    db.add(
        SimulationResult(
            simulation_run_id=run.id,
            summary_json=summary,
            detailed_results_json=detailed,
            assumptions_json=assumptions,
            limitations_json=limitations,
        )
    )
    return run


# =====================================================================
# SYSTEM & CATALOG & STANDARDS
# =====================================================================

@router.get("/system/status")
def system_status():
    settings = get_settings()
    return {
        "product": settings.app_name,
        "version": settings.app_version,
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.gemini_model if settings.gemini_configured else None,
        "engines": ["pandapower", "opendssdirect", "pyomo+appsi_highs", "z3-solver"],
    }


@router.get("/catalog")
def list_catalog(category: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(EquipmentCatalogItemRecord)
    if category:
        q = q.filter(EquipmentCatalogItemRecord.category == category)
    items = q.order_by(EquipmentCatalogItemRecord.category, EquipmentCatalogItemRecord.rated_capacity).all()
    return [
        {
            "id": i.id,
            "catalog_code": i.catalog_code,
            "category": i.category,
            "name": i.name,
            "manufacturer": i.manufacturer,
            "is_sample_data": i.is_sample_data,
            "rated_capacity": i.rated_capacity,
            "rated_capacity_unit": i.rated_capacity_unit,
            "voltage_rating_kv": i.voltage_rating_kv,
            "unit_cost_usd": i.unit_cost_usd,
            "specifications": i.specifications_json,
        }
        for i in items
    ]


@router.post("/catalog", status_code=status.HTTP_201_CREATED)
def add_custom_catalog_item(req: CustomCatalogItemRequest, db: Session = Depends(get_db)):
    existing = db.query(EquipmentCatalogItemRecord).filter(EquipmentCatalogItemRecord.catalog_code == req.catalog_code).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Catalog code '{req.catalog_code}' already exists.")
    item = EquipmentCatalogItemRecord(
        catalog_code=req.catalog_code,
        category=req.category,
        name=req.name,
        manufacturer=req.manufacturer,
        is_sample_data=False,
        rated_capacity=req.rated_capacity,
        rated_capacity_unit=req.rated_capacity_unit,
        voltage_rating_kv=req.voltage_rating_kv,
        unit_cost_usd=req.unit_cost_usd,
        specifications_json=req.specifications,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "catalog_code": item.catalog_code, "name": item.name}


@router.get("/standards")
def list_standards():
    return STANDARDS_REGISTRY


# =====================================================================
# PROJECTS & DEMO PROJECT
# =====================================================================

@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(req: ProjectCreateRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    proj = Project(
        owner_id=user.id,
        name=req.name,
        description=req.description,
        installation_type=req.installation_type,
        standards_jurisdiction=req.standards_jurisdiction,
        frequency_hz=req.frequency_hz,
        nominal_voltage_kv=req.nominal_voltage_kv,
        lv_voltage_kv=req.lv_voltage_kv,
        status="draft",
    )
    db.add(proj)
    db.flush()
    _log_audit(db, proj.id, "create_project", "project", proj.id, {"name": proj.name})
    db.commit()
    db.refresh(proj)
    return _serialize_project(db, proj)


@router.post("/projects/demo", status_code=status.HTTP_201_CREATED)
def create_demo_project(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Create the complete Section 29 Demonstration Project with real specs."""
    proj = Project(
        owner_id=user.id,
        name="Industrial Manufacturing Facility — Electrical Distribution Design",
        description=(
            "Three-phase industrial supply, 2 MW illustrative maximum demand, 415 V LV distribution, "
            "two-transformer architecture, backup diesel generation, 40% critical load assumption, "
            "N-1 redundancy requirement, >=0.92 power factor, $320,000 equipment budget."
        ),
        installation_type="industrial_manufacturing",
        standards_jurisdiction="IEC",
        frequency_hz=50.0,
        nominal_voltage_kv=11.0,
        lv_voltage_kv=0.415,
        status="requirements_defined",
    )
    db.add(proj)
    db.flush()

    raw = RawRequirementInput(
        project_name=proj.name,
        description=proj.description,
        installation_type="industrial_manufacturing",
        standards_jurisdiction="IEC",
        frequency_hz=50.0,
        max_demand=QuantityWithUnit(value=2.0, unit="MW"),
        load_power_factor=0.85,
        critical_load_percent=40.0,
        load_growth_percent=5.0,
        mv_voltage=QuantityWithUnit(value=11.0, unit="kV"),
        lv_voltage=QuantityWithUnit(value=415.0, unit="V"),
        utility_sc_mva=250.0,
        utility_rx_ratio=0.1,
        transformer_count=2,
        transformer_impedance_percent=6.0,
        backup_generator_required=True,
        generator_rating_kva=1500.0,
        default_feeder_length=QuantityWithUnit(value=120.0, unit="m"),
        conductor_material="Cu",
        derating_factor=0.88,
        n_minus_1_required=True,
        redundant_source_required=True,
        max_budget_usd=450000.0,
        cost_priority="balanced",
        v_min_pu=0.95,
        v_max_pu=1.05,
        max_transformer_loading_percent=80.0,
        max_cable_loading_percent=80.0,
        min_power_factor=0.92,
    )
    spec = compile_requirements(raw)
    req_rec = EngineeringRequirementRecord(
        project_id=proj.id,
        version=1,
        source_mode="structured",
        raw_prompt=proj.description,
        specification_json=spec.model_dump(mode="json"),
        assumptions_json=spec.explicit_assumptions,
        missing_parameters_json=spec.missing_parameters,
        clarification_questions_json=spec.clarification_questions,
        spec_hash=spec.compute_hash(),
    )
    db.add(req_rec)
    _log_audit(db, proj.id, "seed_demo_project", "project", proj.id, {"name": proj.name})
    db.commit()
    db.refresh(proj)
    return _serialize_project(db, proj)


def _serialize_project(db: Session, proj: Project) -> Dict[str, Any]:
    arch_count = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.project_id == proj.id).count()
    ver_records = []
    if proj.active_version_id:
        ver_records = (
            db.query(VerificationRecord)
            .filter(
                VerificationRecord.project_id == proj.id,
                VerificationRecord.model_version_id == proj.active_version_id,
                VerificationRecord.is_stale == False,  # noqa: E712
            )
            .all()
        )
    counts = {s.value: 0 for s in VerificationStatus}
    for vr in ver_records:
        counts[vr.status] = counts.get(vr.status, 0) + 1

    latest_opt = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.project_id == proj.id)
        .order_by(OptimizationRun.created_at.desc())
        .first()
    )
    latest_sim = None
    if proj.active_version_id:
        latest_sim = (
            db.query(SimulationRun)
            .filter(
                SimulationRun.project_id == proj.id,
                SimulationRun.model_version_id == proj.active_version_id,
                SimulationRun.analysis_type == "load_flow",
                SimulationRun.is_stale.is_(False),
            )
            .order_by(SimulationRun.created_at.desc())
            .first()
        )

    return {
        "id": proj.id,
        "name": proj.name,
        "description": proj.description,
        "installation_type": proj.installation_type,
        "standards_jurisdiction": proj.standards_jurisdiction,
        "frequency_hz": proj.frequency_hz,
        "nominal_voltage_kv": proj.nominal_voltage_kv,
        "lv_voltage_kv": proj.lv_voltage_kv,
        "active_architecture_id": proj.active_architecture_id,
        "active_version_id": proj.active_version_id,
        "spec_hash": db.query(EngineeringRequirementRecord.spec_hash).filter_by(project_id=proj.id)
                       .order_by(EngineeringRequirementRecord.version.desc()).limit(1).scalar(),
        "status": proj.status,
        "architecture_count": arch_count,
        "verification_summary": counts,
        "latest_simulation_status": latest_sim.status if latest_sim else None,
        "latest_optimization": {
            "id": latest_opt.id,
            "status": latest_opt.status,
            "best_architecture_id": latest_opt.best_architecture_id,
            "objective_value": latest_opt.objective_value,
        } if latest_opt else None,
        "created_at": proj.created_at.isoformat(),
        "updated_at": proj.updated_at.isoformat(),
    }


@router.get("/projects")
def list_projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    projects = db.query(Project).filter(Project.owner_id == user.id).order_by(Project.updated_at.desc()).all()
    return [_serialize_project(db, p) for p in projects]

@router.get("/projects/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    proj = _get_project_or_404(db, project_id)
    _assert_project_access(proj, user)
    return _serialize_project(db, proj)

@router.get("/projects/{project_id}/messages")
def list_project_messages(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _assert_project_access(_get_project_or_404(db, project_id), user)
    messages = (
        db.query(ProjectMessage)
        .filter(ProjectMessage.project_id == project_id)
        .order_by(ProjectMessage.created_at.asc())
        .all()
    )
    return [_message(m) for m in messages]


class MessageRequest(BaseModel):
    content: str = Field(max_length=4000)
    run_id: str | None = Field(default=None, min_length=1, max_length=128)
    case_index: int | None = Field(default=None, strict=True, ge=0)
    restore_id: str | None = Field(default=None, min_length=1, max_length=128)


@router.post("/projects/{project_id}/messages", status_code=status.HTTP_201_CREATED)
def create_project_message(project_id: str, payload: MessageRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = _get_project_or_404(db, project_id)
    _assert_project_access(project, user)
    content = payload.content.strip()
    if (payload.run_id is None) != (payload.case_index is None) or (payload.restore_id and payload.run_id):
        raise HTTPException(422, "Choose a single source for the review.")
    if not content:
        raise HTTPException(status_code=400, detail="Message content is required.")
    user_message = ProjectMessage(project_id=project.id, role="user", content=content)
    db.add(user_message)
    db.flush()
    reply, metadata = _review_instruction(db, project, content, payload.model_dump())
    assistant = ProjectMessage(project_id=project.id, role="assistant", content=reply, metadata_json=metadata)
    db.add(assistant)
    _log_audit(db, project.id, "chat_message", "project_message", user_message.id, {})
    db.commit()
    return [_message(user_message), _message(assistant)]


def _message(item):
    return {"id": item.id, "role": item.role, "content": item.content,
            "created_at": item.created_at.isoformat(), "review": item.metadata_json.get("review")}


def _invalidate_spec(db, project_id, latest, current):
    if latest and latest.spec_hash != current.spec_hash:
        for table in (SimulationRun, VerificationRecord):
            db.query(table).filter_by(project_id=project_id).update({"is_stale": True})
        db.query(ArchitectureCandidate).filter_by(project_id=project_id).update(
            {"feasibility_status": "pending", "rejection_reason": None}
        )


def _claim_version(db, project, expected):
    matched = db.query(Project).filter_by(
        id=project.id, active_version_id=expected, active_architecture_id=project.active_architecture_id
    ).update({"updated_at": datetime.now(timezone.utc)}, synchronize_session=False)
    if matched != 1 or not project.active_architecture_id:
        raise HTTPException(409, "Design changed. Review the current version first.")


def _claim_repair(db, repair, decision):
    if db.query(RepairProposal).filter_by(id=repair.id, status="proposed").update({"status": decision}) != 1:
        raise HTTPException(409, "Repair already decided.")


def _review_instruction(db, project, text, payload):
    if not project.active_architecture_id:
        return "Instruction saved. Define requirements, generate designs and select an architecture first.", {}
    arch, ver, net = _get_arch_and_network(db, project.active_architecture_id)
    if arch.project_id != project.id or project.active_version_id != ver.id:
        raise HTTPException(409, "Select the current architecture before continuing.")
    spec = _get_latest_spec(db, project.id)
    data = {"architecture_id": arch.id, "base_version_id": ver.id, "version": ver.version_number,
            "spec_hash": spec.compute_hash(), "base_hash": net.compute_model_hash(),
            "base_cost": arch.estimated_capex_usd, "instruction": text}
    point = {}
    if payload.get("run_id"):
        run = _study(db, project.id, payload["run_id"])
        if run.is_stale or run.model_version_id != ver.id or run.solver_config_json["spec_hash"] != data["spec_hash"]:
            raise HTTPException(409, "Start a sweep on the current model and requirements.")
        index = payload.get("case_index")
        if type(index) is not int or not 0 <= index < len(run.result.detailed_results_json["cases"]):
            raise HTTPException(422, "Choose a completed sample.")
        point = run.solver_config_json["points"][index]
        data["reference"] = f"{run.id}/{index}"
        data["bounds"] = run.solver_config_json["bounds"]
    if text.lower().rstrip(".?") in ("check voltage and loading", "show the voltage profile", "run load flow"):
        data.update(state="reading", before=evaluate(net, spec, **point))
        return f"AC operating point for {arch.name}, version {ver.version_number}.", {"review": data}
    try:
        if payload.get("restore_id"):
            old = db.query(NetworkModelVersion).filter_by(id=payload["restore_id"], is_temporary=False,
                                                         network_model_id=ver.network_model_id).first()
            if not old:
                raise HTTPException(404, "Version not found in this design.")
            draft = ElectricalNetwork.model_validate(old.canonical_json)
            if not validate_network(draft).is_valid or draft.compute_model_hash() == net.compute_model_hash():
                raise ValueError("Choose a different, valid version of this design.")
            cost = sum(o.unit_cost_usd or 0 for o in draft.all_components()) - sum(
                o.unit_cost_usd or 0 for o in net.all_components())
            data["instruction"] = f"Restore version {old.version_number} ({old.id})"
        else:
            draft, cost = propose(net, text)
    except ValueError as exc:
        return f"No model change. {exc}", {}
    diff = compute_invalidation_diff(net, draft)
    data.update(state="proposed", delta=changes(net, draft), cost_delta=round(cost, 2),
                invalidated=diff.invalidated_rule_codes, draft_hash=draft.compute_model_hash(),
                before=evaluate(net, spec, **point), after=evaluate(draft, spec, **point))
    if data["after"]["outcome"] == "INCONCLUSIVE":
        data["state"] = "inconclusive"
    return (f"Version {ver.version_number} remains active. Review the calculated effects before applying. "
            "Costs use illustrative equipment data. Protection settings are unchanged.",
            {"review": data, "draft": draft.model_dump(mode="json")})


@router.post("/projects/{project_id}/messages/{message_id}/{decision}")
def decide_change(project_id: str, message_id: str, decision: str, background: BackgroundTasks, db: Session = Depends(get_db)):
    project = _get_project_or_404(db, project_id)
    msg = db.query(ProjectMessage).filter_by(id=message_id, project_id=project_id, role="assistant").first()
    if not msg or decision not in ("approve", "reject"):
        raise HTTPException(404, "Review not found.")
    review = dict(msg.metadata_json.get("review", {}))
    if review.get("state") != "proposed":
        raise HTTPException(409, "This change is not pending.")
    if decision == "reject":
        # Serialize decisions so a stale browser cannot reject an approved version.
        db.query(Project).filter_by(id=project_id).update({"updated_at": datetime.now(timezone.utc)})
        db.refresh(msg)
        if msg.metadata_json["review"]["state"] != "proposed":
            raise HTTPException(409, "Already decided.")
        msg.metadata_json = {"review": {**review, "state": "rejected"}}
        _log_audit(db, project_id, "reject_change", "project_message", msg.id)
        db.commit()
        return _message(msg)
    _claim_version(db, project, review["base_version_id"])
    db.refresh(msg)
    arch, ver, current = _get_arch_and_network(db, project.active_architecture_id)
    spec = _get_latest_spec(db, project_id)
    if (msg.metadata_json["review"]["state"] != "proposed" or arch.project_id != project_id
            or arch.id != review["architecture_id"] or ver.id != review["base_version_id"]
            or review["spec_hash"] != spec.compute_hash() or review["base_hash"] != current.compute_model_hash()
            or review["base_cost"] != arch.estimated_capex_usd):
        raise HTTPException(409, "The review is outdated. Preview the instruction again.")
    draft = ElectricalNetwork.model_validate(msg.metadata_json["draft"])
    if draft.compute_model_hash() != review["draft_hash"] or not validate_network(draft).is_valid:
        raise HTTPException(409, "Draft validation failed. Preview again.")
    arch.estimated_capex_usd = round(review["base_cost"] + review["cost_delta"], 2)
    update = _change_network(db, project_id, NetworkUpdateRequest(
        network=draft.model_dump(mode="json"), change_summary=review["instruction"]), commit=False)
    version = db.get(NetworkModelVersion, update["version_id"])
    accepted = ElectricalNetwork.model_validate(version.canonical_json)
    pc = run_proofcheck(accepted, spec, estimated_capex_usd=arch.estimated_capex_usd)
    project.status = "verified" if pc.overall_verified else "review_required"
    review.update(state="approved", new_version=version.version_number, new_version_id=version.id,
                  proofcheck=pc.counts, overall_verified=pc.overall_verified)
    if "bounds" in review:
        repeat = _queue_challenge(db, background, project_id, arch.id, version, accepted, spec,
                                  Bounds.model_validate(review["bounds"]))
        review["repeat_id"] = repeat.id
    msg.metadata_json = {"review": review}
    _log_audit(db, project.id, "approve_change", "project_message", msg.id, {"version_id": version.id})
    _store_verification(db, arch, version, accepted, spec, pc)
    return _message(msg)


def _serialize_db_record(record: Any) -> Dict[str, Any]:
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


@router.get("/projects/{project_id}/export")
def export_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Return a portable JSON snapshot of the project's engineering data and evidence."""
    proj = _get_project_or_404(db, project_id)
    _assert_project_access(proj, user)
    models = db.query(NetworkModel).filter(NetworkModel.project_id == project_id).order_by(NetworkModel.created_at).all()
    model_ids = [model.id for model in models]
    versions = (
        db.query(NetworkModelVersion)
        .filter(NetworkModelVersion.network_model_id.in_(model_ids))
        .order_by(NetworkModelVersion.version_number)
        .all()
    ) if model_ids else []
    simulations = (
        db.query(SimulationRun)
        .filter(SimulationRun.project_id == project_id)
        .order_by(SimulationRun.created_at)
        .all()
    )
    reports = db.query(ReportExport).filter(ReportExport.project_id == project_id).order_by(ReportExport.created_at).all()

    return {
        "format": "circuitproof-project-export",
        "format_version": "1.0",
        "messages": [_serialize_db_record(m) for m in db.query(ProjectMessage).filter_by(
            project_id=project_id).order_by(ProjectMessage.created_at)],
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "project": _serialize_project(db, proj),
        "requirements": [
            _serialize_db_record(item)
            for item in db.query(EngineeringRequirementRecord)
            .filter(EngineeringRequirementRecord.project_id == project_id)
            .order_by(EngineeringRequirementRecord.version)
            .all()
        ],
        "network_models": [
            {
                **_serialize_db_record(model),
                "versions": [_serialize_db_record(version) for version in versions if version.network_model_id == model.id],
            }
            for model in models
        ],
        "architectures": [
            _serialize_db_record(item)
            for item in db.query(ArchitectureCandidate)
            .filter(ArchitectureCandidate.project_id == project_id)
            .order_by(ArchitectureCandidate.created_at)
            .all()
        ],
        "simulations": [
            {
                **_serialize_db_record(run),
                "result": _serialize_db_record(run.result) if run.result else None,
            }
            for run in simulations
        ],
        "optimization_runs": [
            _serialize_db_record(item)
            for item in db.query(OptimizationRun)
            .filter(OptimizationRun.project_id == project_id)
            .order_by(OptimizationRun.created_at)
            .all()
        ],
        "verification_records": [
            _serialize_db_record(item)
            for item in db.query(VerificationRecord)
            .filter(VerificationRecord.project_id == project_id)
            .order_by(VerificationRecord.created_at)
            .all()
        ],
        "evidence_packages": [
            _serialize_db_record(item)
            for item in db.query(EvidencePackage)
            .filter(EvidencePackage.project_id == project_id)
            .order_by(EvidencePackage.created_at)
            .all()
        ],
        "repair_proposals": [
            _serialize_db_record(item)
            for item in db.query(RepairProposal)
            .filter(RepairProposal.project_id == project_id)
            .order_by(RepairProposal.created_at)
            .all()
        ],
        "contingency_scenarios": [
            _serialize_db_record(item)
            for item in db.query(ContingencyScenario)
            .filter(ContingencyScenario.project_id == project_id)
            .order_by(ContingencyScenario.created_at)
            .all()
        ],
        "reports": [
            {
                "id": report.id,
                "report_format": report.report_format,
                "report_hash": report.report_hash,
                "created_at": report.created_at,
            }
            for report in reports
        ],
        "audit_logs": [
            _serialize_db_record(item)
            for item in db.query(AuditLog)
            .filter(AuditLog.project_id == project_id)
            .order_by(AuditLog.created_at)
            .all()
        ],
    }


@router.put("/projects/{project_id}")
def update_project(project_id: str, req: ProjectUpdateRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    proj = _get_project_or_404(db, project_id)
    _assert_project_access(proj, user)
    if req.name is not None:
        proj.name = req.name
    if req.description is not None:
        proj.description = req.description
    if req.status is not None:
        proj.status = req.status
    _log_audit(db, proj.id, "update_project", "project", proj.id)
    db.commit()
    db.refresh(proj)
    return _serialize_project(db, proj)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    proj = _get_project_or_404(db, project_id)
    _assert_project_access(proj, user)
    db.delete(proj)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =====================================================================
# REQUIREMENTS INTERPRETER & VALIDATION
# =====================================================================

@router.post("/projects/{project_id}/requirements")
def save_requirements(project_id: str, req: SaveStructuredRequirementsRequest, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    if req.specification is not None:
        spec = req.specification
    elif req.raw_input is not None:
        spec = compile_requirements(req.raw_input)
    else:
        raise HTTPException(status_code=400, detail="Provide either raw_input or specification.")

    latest = (
        db.query(EngineeringRequirementRecord)
        .filter(EngineeringRequirementRecord.project_id == project_id)
        .order_by(EngineeringRequirementRecord.version.desc())
        .first()
    )
    next_ver = (latest.version + 1) if latest else 1
    rec = EngineeringRequirementRecord(
        project_id=project_id,
        version=next_ver,
        source_mode="structured",
        specification_json=spec.model_dump(mode="json"),
        assumptions_json=spec.explicit_assumptions,
        missing_parameters_json=spec.missing_parameters,
        clarification_questions_json=spec.clarification_questions,
        spec_hash=spec.compute_hash(),
    )
    db.add(rec)
    db.flush()
    proj.status = "requirements_defined"
    proj.nominal_voltage_kv = spec.mv_voltage_kv or proj.nominal_voltage_kv
    proj.lv_voltage_kv = spec.lv_voltage_kv
    proj.frequency_hz = spec.frequency_hz
    _invalidate_spec(db, project_id, latest, rec)
    _log_audit(db, project_id, "save_requirements", "requirements", rec.id, {"version": next_ver})
    db.commit()
    return {
        "id": rec.id,
        "version": rec.version,
        "spec_hash": rec.spec_hash,
        "specification": spec.model_dump(mode="json"),
    }


@router.get("/projects/{project_id}/requirements")
def get_requirements(project_id: str, db: Session = Depends(get_db)):
    _get_project_or_404(db, project_id)
    rec = (
        db.query(EngineeringRequirementRecord)
        .filter(EngineeringRequirementRecord.project_id == project_id)
        .order_by(EngineeringRequirementRecord.version.desc())
        .first()
    )
    if not rec:
        return None
    return {
        "id": rec.id,
        "version": rec.version,
        "source_mode": rec.source_mode,
        "raw_prompt": rec.raw_prompt,
        "spec_hash": rec.spec_hash,
        "specification": rec.specification_json,
        "assumptions": rec.assumptions_json,
        "missing_parameters": rec.missing_parameters_json,
        "clarification_questions": rec.clarification_questions_json,
        "created_at": rec.created_at.isoformat(),
    }


@router.post("/projects/{project_id}/requirements/interpret")
def interpret_requirements(project_id: str, req: NLInterpretRequest, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    result = interpret_natural_language_requirements(
        req.prompt, apply_explicit_assumptions=req.apply_explicit_assumptions
    )
    if req.save_to_project:
        latest = (
            db.query(EngineeringRequirementRecord)
            .filter(EngineeringRequirementRecord.project_id == project_id)
            .order_by(EngineeringRequirementRecord.version.desc())
            .first()
        )
        next_ver = (latest.version + 1) if latest else 1
        spec = result.compiled_spec
        rec = EngineeringRequirementRecord(
            project_id=project_id,
            version=next_ver,
            source_mode="natural_language",
            raw_prompt=req.prompt,
            specification_json=spec.model_dump(mode="json"),
            assumptions_json=spec.explicit_assumptions,
            missing_parameters_json=spec.missing_parameters,
            clarification_questions_json=spec.clarification_questions,
            spec_hash=spec.compute_hash(),
        )
        db.add(rec)
        db.flush()
        proj.status = "requirements_defined"
        proj.nominal_voltage_kv = spec.mv_voltage_kv or proj.nominal_voltage_kv
        proj.lv_voltage_kv = spec.lv_voltage_kv
        _invalidate_spec(db, project_id, latest, rec)
        _log_audit(db, project_id, "interpret_nl_requirements", "requirements", rec.id, {"mode": result.mode_used})
        db.commit()
    return result.model_dump(mode="json")


@router.post("/projects/{project_id}/requirements/validate")
def validate_requirements_endpoint(req: SaveStructuredRequirementsRequest):
    if req.specification is not None:
        spec = req.specification
    elif req.raw_input is not None:
        spec = compile_requirements(req.raw_input)
    else:
        raise HTTPException(status_code=400, detail="Provide raw_input or specification.")
    return {
        "valid": True,
        "spec_hash": spec.compute_hash(),
        "missing_parameters": spec.missing_parameters,
        "explicit_assumptions": spec.explicit_assumptions,
        "clarification_questions": spec.clarification_questions,
        "specification": spec.model_dump(mode="json"),
    }


# =====================================================================
# CANONICAL NETWORK MODEL & DEPENDENCY INVALIDATION
# =====================================================================

@router.get("/projects/{project_id}/network")
def get_active_network(project_id: str, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    if not proj.active_version_id:
        return None
    ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == proj.active_version_id).first()
    if not ver:
        return None
    return {
        "version_id": ver.id,
        "version_number": ver.version_number,
        "model_hash": ver.model_hash,
        "schema_version": ver.schema_version,
        "change_summary": ver.change_summary,
        "network": ver.canonical_json,
    }


@router.post("/projects/{project_id}/network")
def create_or_set_network(project_id: str, req: NetworkUpdateRequest, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    canonical = ElectricalNetwork.import_json(req.network)
    canonical.project_id = project_id
    val = validate_network(canonical, allow_disconnected=True)

    net_model = NetworkModel(
        project_id=project_id,
        name=canonical.name,
        architecture_type=canonical.architecture_type,
    )
    db.add(net_model)
    db.flush()
    ver = _persist_network_version(db, net_model, canonical, req.change_summary)
    proj.active_version_id = ver.id
    _log_audit(db, project_id, "create_network_model", "network_version", ver.id, {"model_hash": ver.model_hash})
    db.commit()
    return {
        "version_id": ver.id,
        "version_number": ver.version_number,
        "model_hash": ver.model_hash,
        "validation": val.model_dump(mode="json"),
        "network": ver.canonical_json,
    }


@router.put("/projects/{project_id}/network")
def update_active_network(project_id: str, req: NetworkUpdateRequest, db: Session = Depends(get_db)):
    return _change_network(db, project_id, req, commit=True)


def _change_network(db, project_id, req, *, commit):
    proj = _get_project_or_404(db, project_id)
    if not proj.active_version_id:
        return create_or_set_network(project_id, req, db)

    prev_ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == proj.active_version_id).first()
    if not prev_ver:
        raise HTTPException(status_code=404, detail="Previous active network version not found.")

    prev_net = ElectricalNetwork.model_validate(prev_ver.canonical_json)
    new_net = ElectricalNetwork.import_json(req.network)
    new_net.project_id = project_id

    net_model = db.query(NetworkModel).filter(NetworkModel.id == prev_ver.network_model_id).first()
    new_ver = _persist_network_version(db, net_model, new_net, req.change_summary, parent_version_id=prev_ver.id)
    proj.active_version_id = new_ver.id

    # Update active architecture candidate pointer to point at new version
    if proj.active_architecture_id:
        arch = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.id == proj.active_architecture_id).first()
        if arch:
            arch.model_version_id = new_ver.id

            arch.feasibility_status = "pending"
            arch.rejection_reason = None
    proj.status = "verification_pending"
    db.query(SimulationRun).filter(
        SimulationRun.model_version_id == prev_ver.id,
        SimulationRun.analysis_type.in_(["adversary", "daily_study"]),
    ).update({"is_stale": True})
    # Dependency-aware selective invalidation!
    diff = compute_invalidation_diff(prev_net, new_net)

    # Persist DAG edges for this version
    for edge in diff.edges:
        db.add(
            DependencyEdge(
                project_id=project_id,
                model_version_id=new_ver.id,
                source_node_id=edge.source_node_id,
                source_node_type=edge.source_node_type,
                source_hash=edge.source_hash,
                target_node_id=edge.target_node_id,
                target_node_type=edge.target_node_type,
                relationship_type=edge.relationship_type,
            )
        )

    # Mark affected previous simulation runs & verification records stale,
    # while cloning/preserving unaffected evidence onto the new version with provenance note!
    if diff.invalidated_analyses:
        prev_sims = (
            db.query(SimulationRun)
            .filter(SimulationRun.project_id == project_id, SimulationRun.model_version_id == prev_ver.id)
            .all()
        )
        for s in prev_sims:
            if s.analysis_type in diff.invalidated_analyses:
                s.is_stale = True

    prev_verifs = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.project_id == project_id, VerificationRecord.model_version_id == prev_ver.id, VerificationRecord.is_stale.is_(False))
        .all()
    )
    preserved_count = 0
    invalidated_count = 0
    for vr in prev_verifs:
        if vr.rule_code in diff.invalidated_rule_codes:
            vr.is_stale = True
            invalidated_count += 1
            # Insert PENDING record on new version so UI immediately displays what needs reverification
            db.add(
                VerificationRecord(
                    project_id=project_id,
                    model_version_id=new_ver.id,
                    requirement_id=vr.requirement_id,
                    rule_code=vr.rule_code,
                    category=vr.category,
                    status=VerificationStatus.PENDING.value,
                    input_model_hash=new_ver.model_hash,
                    input_parameters_json={},
                    calculation_engine=vr.calculation_engine,
                    engine_version=vr.engine_version,
                    explanation=f"Invalidated by changes to {diff.changed_component_ids or diff.added_component_ids or diff.removed_component_ids}. Re-run ProofCheck.",
                    limitations_json=[],
                    evidence_hash=hashlib.sha256(f"PENDING-{new_ver.id}-{vr.rule_code}".encode()).hexdigest(),
                    is_stale=False,
                )
            )
        else:
            preserved_count += 1
            # Preserve unaffected evidence on new version (only if its inputs were untouched!)
            db.add(
                VerificationRecord(
                    project_id=project_id,
                    model_version_id=new_ver.id,
                    requirement_id=vr.requirement_id,
                    rule_code=vr.rule_code,
                    category=vr.category,
                    status=vr.status,
                    input_model_hash=vr.input_model_hash,
                    input_parameters_json=vr.input_parameters_json,
                    calculation_engine=vr.calculation_engine,
                    engine_version=vr.engine_version,
                    solver_config_json=vr.solver_config_json,
                    calculated_value=vr.calculated_value,
                    units=vr.units,
                    acceptance_threshold=vr.acceptance_threshold,
                    tolerance=vr.tolerance,
                    numerical_margin=vr.numerical_margin,
                    explanation=f"[Preserved via DAG — unaffected inputs] {vr.explanation}",
                    limitations_json=vr.limitations_json,
                    evidence_hash=vr.evidence_hash,
                    is_stale=False,
                )
            )

    _log_audit(
        db, project_id, "update_network_dag_invalidate", "network_version", new_ver.id,
        {
            "changed_components": diff.changed_component_ids,
            "invalidated_rules": diff.invalidated_rule_codes,
            "preserved_rules": diff.preserved_rule_codes,
        },
    )
    if commit:
        db.commit()
    else:
        db.flush()

    return {
        "version_id": new_ver.id,
        "version_number": new_ver.version_number,
        "model_hash": new_ver.model_hash,
        "invalidation_diff": diff.model_dump(mode="json"),
        "preserved_evidence_count": preserved_count,
        "invalidated_evidence_count": invalidated_count,
        "network": new_ver.canonical_json,
    }


@router.get("/projects/{project_id}/network/versions")
def list_network_versions(project_id: str, db: Session = Depends(get_db)):
    _get_project_or_404(db, project_id)
    versions = (
        db.query(NetworkModelVersion)
        .join(NetworkModel, NetworkModelVersion.network_model_id == NetworkModel.id)
        .filter(NetworkModel.project_id == project_id, NetworkModelVersion.is_temporary == False)  # noqa: E712
        .order_by(NetworkModelVersion.created_at.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "network_model_id": v.network_model_id,
            "model_hash": v.model_hash,
            "change_summary": v.change_summary,
            "created_at": v.created_at.isoformat(),
        }
        for v in versions
    ]


@router.post("/projects/{project_id}/network/validate")
def validate_network_endpoint(req: NetworkUpdateRequest):
    canonical = ElectricalNetwork.import_json(req.network)
    return validate_network(canonical).model_dump(mode="json")


@router.get("/projects/{project_id}/dependency-dag")
def get_dependency_dag(project_id: str, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    if not proj.active_version_id:
        return {"nodes": [], "edges": []}
    ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == proj.active_version_id).first()
    if not ver:
        return {"nodes": [], "edges": []}
    net = ElectricalNetwork.model_validate(ver.canonical_json)
    g = build_dependency_dag(net)
    return {
        "model_version_id": ver.id,
        "model_hash": ver.model_hash,
        "nodes": [{"id": n, **data} for n, data in g.nodes(data=True)],
        "edges": [{"source": u, "target": v, **data} for u, v, data in g.edges(data=True)],
    }


# =====================================================================
# ARCHITECTURE GENERATION & SELECTION
# =====================================================================

@router.post("/projects/{project_id}/architectures/generate")
def generate_architectures_endpoint(
    project_id: str,
    req: GenerateArchitecturesRequest = GenerateArchitecturesRequest(),
    db: Session = Depends(get_db),
):
    proj = _get_project_or_404(db, project_id)
    spec = _get_latest_spec(db, project_id)
    generated: List[GeneratedArchitecture] = generate_candidate_architectures(spec, req.requested_topologies)

    # Clear previous un-selected candidates if regenerating? Keep history or replace:
    created_records: List[Dict[str, Any]] = []
    for gen in generated:
        net_model = NetworkModel(
            project_id=project_id,
            name=gen.name,
            architecture_type=gen.topology_type,
        )
        db.add(net_model)
        db.flush()
        ver = _persist_network_version(
            db, net_model, gen.network, f"Generated {gen.topology_type} architecture"
        )
        cand = ArchitectureCandidate(
            project_id=project_id,
            model_version_id=ver.id,
            name=gen.name,
            topology_type=gen.topology_type,
            feasibility_status=gen.feasibility_status,
            estimated_capex_usd=gen.estimated_capex_usd,
            assumptions_json=gen.assumptions,
            limitations_json=gen.limitations,
            rejection_reason=gen.rejection_reason,
            is_selected=False,
        )
        db.add(cand)
        db.flush()
        created_records.append(_serialize_architecture(cand, ver, gen.equipment_inventory))

    proj.status = "architectures_generated"
    _log_audit(db, project_id, "generate_architectures", "project", project_id, {"count": len(created_records)})
    db.commit()
    return created_records


def _serialize_architecture(
    cand: ArchitectureCandidate,
    ver: NetworkModelVersion,
    inventory: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    return {
        "id": cand.id,
        "project_id": cand.project_id,
        "model_version_id": cand.model_version_id,
        "network_model_id": ver.network_model_id,
        "version_number": ver.version_number,
        "model_hash": ver.model_hash,
        "name": cand.name,
        "topology_type": cand.topology_type,
        "feasibility_status": cand.feasibility_status,
        "estimated_capex_usd": cand.estimated_capex_usd,
        "assumptions": cand.assumptions_json,
        "limitations": cand.limitations_json,
        "rejection_reason": cand.rejection_reason,
        "is_selected": cand.is_selected,
        "equipment_inventory": inventory or [],
        "network": ver.canonical_json,
        "created_at": cand.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/architectures")
def list_architectures(project_id: str, db: Session = Depends(get_db)):
    _get_project_or_404(db, project_id)
    cands = (
        db.query(ArchitectureCandidate)
        .filter(ArchitectureCandidate.project_id == project_id)
        .order_by(ArchitectureCandidate.created_at.asc())
        .all()
    )
    out = []
    for c in cands:
        ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == c.model_version_id).first()
        if ver:
            out.append(_serialize_architecture(c, ver))
    return out


@router.get("/architectures/{architecture_id}")
def get_architecture(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, _ = _check_arch_access(db, architecture_id, user)
    return _serialize_architecture(arch, ver)

@router.post("/architectures/{architecture_id}/select")
def select_architecture(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, _ = _check_arch_access(db, architecture_id, user)
    proj = _get_project_or_404(db, arch.project_id)
    db.query(ArchitectureCandidate).filter(ArchitectureCandidate.project_id == proj.id).update({"is_selected": False})
    arch.is_selected = True
    proj.active_architecture_id = arch.id
    proj.active_version_id = ver.id
    proj.status = "architecture_selected"
    _log_audit(db, proj.id, "select_architecture", "architecture", arch.id, {"name": arch.name})
    db.commit()
    return _serialize_architecture(arch, ver)


# =====================================================================
# ELECTRICAL SIMULATIONS (LOAD FLOW, SHORT CIRCUIT, PROTECTION, CONTINGENCY, OPENDSS)
# =====================================================================

def _study(db, project_id, run_id):
    run = db.query(SimulationRun).filter_by(id=run_id, project_id=project_id, analysis_type="adversary").first()
    if not run or not run.result:
        raise HTTPException(404, "Study not found.")
    return run


def _study_summary(run, project):
    return {"id": run.id, "status": run.status, "created_at": run.created_at.isoformat(),
            "version": run.solver_config_json["base_version"], "version_id": run.model_version_id,
            "current": not run.is_stale and run.model_version_id == project.active_version_id,
            "counts": run.result.summary_json, "error": run.error_message}


@router.post("/projects/{project_id}/challenges", status_code=202)
def start_challenge(project_id: str, bounds: Bounds, background: BackgroundTasks, db: Session = Depends(get_db)):
    project = _get_project_or_404(db, project_id)
    if not project.active_architecture_id:
        raise HTTPException(409, "Select an architecture to challenge.")
    arch, ver, net = _get_arch_and_network(db, project.active_architecture_id)
    if arch.project_id != project_id or project.active_version_id != ver.id:
        raise HTTPException(409, "Reselect the architecture before starting.")
    spec = _get_latest_spec(db, project_id)
    run = _queue_challenge(db, background, project_id, arch.id, ver, net, spec, bounds)
    db.commit()
    return {"id": run.id}


def _queue_challenge(db, background, project_id, architecture_id, ver, net, spec, bounds):
    try:
        config = manifest(net, spec, ver, architecture_id, bounds)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    run = _persist_simulation(db, project_id, ver.id, config["model_hash"], "adversary", "pandapower",
                              config["engine_version"], "running", False, 0, {}, {"cases": []},
                              config["assumptions"], config["limitations"], scenario_name=METHOD)
    run.solver_config_json = config
    _log_audit(db, project_id, "challenge", "simulation", run.id, config["bounds"])
    background.add_task(run_sweep, db.get_bind(), run.id)
    return run


@router.get("/projects/{project_id}/challenges")
def challenge_history(project_id: str, db: Session = Depends(get_db)):
    project = _get_project_or_404(db, project_id)
    runs = db.query(SimulationRun).filter_by(project_id=project_id, analysis_type="adversary").order_by(
        SimulationRun.created_at.desc()).limit(50)
    return [_study_summary(run, project) for run in runs if run.result]


@router.get("/projects/{project_id}/challenges/{run_id}")
def challenge_detail(project_id: str, run_id: str, db: Session = Depends(get_db)):
    run = _study(db, project_id, run_id)
    return {**_study_summary(run, _get_project_or_404(db, project_id)),
            "config": run.solver_config_json, "cases": run.result.detailed_results_json["cases"],
            "canonical": db.get(NetworkModelVersion, run.model_version_id).canonical_json}


@router.post("/projects/{project_id}/challenges/{run_id}/replay/{index}")
def replay_challenge(project_id: str, run_id: str, index: int, db: Session = Depends(get_db)):
    run = _study(db, project_id, run_id)
    cases = run.result.detailed_results_json["cases"]
    if not 0 <= index < len(cases):
        raise HTTPException(404, "Sample not found.")
    try:
        net, spec = source(db, run)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    case = sample_with_trials(net, spec, **run.solver_config_json["points"][index])
    same = all(cases[index].get(k) == v for k, v in case.items())
    _log_audit(db, project_id, "replay_challenge", "simulation", run_id, {"index": index, "matches": same})
    db.commit()
    return {"matches": same, "case": case, "reference": cases[index]["reference"]}


@router.post("/architectures/{architecture_id}/daily-study")
def daily_study(architecture_id: str, sun: float = Query(1, ge=0, le=1.2),
                wind: float = Query(8, ge=0, le=35), demand: float = Query(1, gt=0, le=2),
                db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, version, network = _check_arch_access(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    base_hash = network.compute_model_hash()
    limits = spec.constraints
    for bus in network.buses:
        bus.v_min_pu, bus.v_max_pu = limits.v_min_pu, limits.v_max_pu
    for item in [*network.cables, *network.lines]:
        item.max_loading_percent = min(item.max_loading_percent, limits.max_cable_loading_percent)
    for item in network.transformers:
        item.max_loading_percent = min(item.max_loading_percent, limits.max_transformer_loading_percent)
    started = time.perf_counter()
    try:
        rows = run_day(network, sun, wind, demand)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    summary = {"hours": len(rows), "hours_with_violations": sum(bool(row["violations"]) for row in rows),
               "balanced": all(row["balanced"] for row in rows)}
    run = _persist_simulation(
        db, arch.project_id, version.id, base_hash, "daily_study", "pandapower", pandapower.__version__,
        "completed", True, (time.perf_counter() - started) * 1000, summary, {"hours": rows},
        [*network.assumptions, "Illustrative hourly demand and resource profiles."],
        ["Balanced hourly steady states. No measured weather, transient or protection study."],
        scenario_name="illustrative-day-v1",
    )
    run.solver_config_json = {"sun": sun, "wind": wind, "demand": demand, "algorithm": "nr",
                              "spec_hash": spec.compute_hash(), "constraints": limits.model_dump(mode="json")}
    db.commit()
    return rows


@router.post("/architectures/{architecture_id}/load-flow")
def run_load_flow_endpoint(architecture_id: str, algorithm: str = "nr", db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    alg = "bfsw" if algorithm == "bfsw" else "nr"
    lf = run_load_flow(
        net,
        algorithm=alg,
        v_min_override_pu=spec.constraints.v_min_pu,
        v_max_override_pu=spec.constraints.v_max_pu,
    )
    tx_report = analyze_transformers(net, lf)
    cbl_report = analyze_cables(net, lf, target_pf=spec.constraints.min_power_factor)
    v_report = analyze_voltage_profile(lf, max_allowed_drop_percent=spec.feeders.max_voltage_drop_percent)

    payload = {
        "load_flow": lf.model_dump(mode="json"),
        "voltage_analysis": v_report.model_dump(mode="json"),
        "transformer_analysis": tx_report.model_dump(mode="json"),
        "cable_analysis": cbl_report.model_dump(mode="json"),
    }
    _persist_simulation(
        db,
        project_id=arch.project_id,
        model_version_id=ver.id,
        model_hash=lf.input_model_hash,
        analysis_type="load_flow",
        engine_name=lf.engine_name,
        engine_version=lf.engine_version,
        status_str=lf.status,
        converged=lf.converged,
        exec_ms=lf.execution_time_ms,
        summary={
            "losses_mw": lf.power_balance.total_losses_mw if lf.power_balance else None,
            "facility_pf": lf.power_balance.facility_power_factor if lf.power_balance else None,
            "voltage_violations": len(lf.voltage_violations),
        },
        detailed=payload,
        assumptions=lf.assumptions,
        limitations=lf.limitations,
        error_message=lf.error_message,
    )
    db.commit()
    return payload


@router.post("/architectures/{architecture_id}/simulate")
def simulate_architecture_bundle(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Run load flow + short circuit + protection + contingency bundle."""
    lf_bundle = run_load_flow_endpoint(architecture_id, db=db, user=user)
    sc_res = run_short_circuit_endpoint(architecture_id, db=db, user=user)
    prot_res = run_protection_endpoint(architecture_id, db=db, user=user)
    cont_res = run_contingency_endpoint(architecture_id, db=db, user=user)
    return {
        **lf_bundle,
        "short_circuit": sc_res,
        "protection": prot_res,
        "contingency": cont_res,
    }


@router.post("/architectures/{architecture_id}/short-circuit")
def run_short_circuit_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    sc = run_short_circuit(net)
    _persist_simulation(
        db,
        project_id=arch.project_id,
        model_version_id=ver.id,
        model_hash=sc.input_model_hash,
        analysis_type="short_circuit",
        engine_name=sc.engine_name,
        engine_version=sc.engine_version,
        status_str=sc.status,
        converged=(sc.status == "completed"),
        exec_ms=sc.execution_time_ms,
        summary={"max_ikss_ka": max((b.ikss_max_ka or 0.0) for b in sc.bus_faults) if sc.bus_faults else None},
        detailed=sc.model_dump(mode="json"),
        assumptions=sc.assumptions,
        limitations=sc.limitations,
        error_message=sc.error_message,
    )
    db.commit()
    return sc.model_dump(mode="json")


@router.post("/architectures/{architecture_id}/voltage-analysis")
def run_voltage_analysis_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, _, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    lf = run_load_flow(net, v_min_override_pu=spec.constraints.v_min_pu, v_max_override_pu=spec.constraints.v_max_pu)
    return analyze_voltage_profile(lf, spec.feeders.max_voltage_drop_percent).model_dump(mode="json")


@router.post("/architectures/{architecture_id}/protection-analysis")
def run_protection_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    sc = run_short_circuit(net)
    prot = analyze_protection_coordination(net, sc, cti_required_s=spec.protection.coordination_time_margin_s)
    _persist_simulation(
        db,
        project_id=arch.project_id,
        model_version_id=ver.id,
        model_hash=net.compute_model_hash(),
        analysis_type="protection",
        engine_name="CircuitProof IDMT",
        engine_version="1.0.0",
        status_str=prot.overall_status,
        converged=(prot.overall_status in ("PASS", "FAIL")),
        exec_ms=1.0,
        summary={"overall_status": prot.overall_status, "pairs": len(prot.relay_pairs)},
        detailed=prot.model_dump(mode="json"),
        assumptions=prot.assumptions,
        limitations=[],
    )
    db.commit()
    return prot.model_dump(mode="json")


@router.post("/architectures/{architecture_id}/contingency-analysis")
def run_contingency_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    cont = run_n_minus_1_contingency(net)

    # Store normalized ContingencyScenario rows
    db.query(ContingencyScenario).filter(
        ContingencyScenario.project_id == arch.project_id,
        ContingencyScenario.model_version_id == ver.id,
    ).delete()
    for ev in cont.events:
        db.add(
            ContingencyScenario(
                project_id=arch.project_id,
                model_version_id=ver.id,
                scenario_name=ev.scenario_name,
                outage_element_type=ev.outage_element_type,
                outage_element_id=ev.outage_element_id,
                survived_critical_loads=ev.survived_critical_loads,
                disconnected_loads_json=ev.disconnected_loads,
                overloaded_elements_json=ev.overloaded_elements,
                voltage_violations_json=ev.voltage_violations,
                results_json=ev.model_dump(mode="json"),
            )
        )
    _persist_simulation(
        db,
        project_id=arch.project_id,
        model_version_id=ver.id,
        model_hash=cont.input_model_hash,
        analysis_type="contingency",
        engine_name="pandapower + NetworkX",
        engine_version="3.0.0",
        status_str="PASS" if cont.n_minus_1_passed else "FAIL",
        converged=True,
        exec_ms=5.0,
        summary={"passed_events": cont.passed_events, "total_events": cont.total_events},
        detailed=cont.model_dump(mode="json"),
        assumptions=[],
        limitations=cont.limitations,
    )
    db.commit()
    return cont.model_dump(mode="json")


@router.post("/architectures/{architecture_id}/opendss-cross-validation")
def run_opendss_cross_val_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    report = run_opendss_cross_validation(net)
    _persist_simulation(
        db,
        project_id=arch.project_id,
        model_version_id=ver.id,
        model_hash=report.input_model_hash,
        analysis_type="opendss_cross_val",
        engine_name="opendssdirect.py",
        engine_version=report.opendss_version,
        status_str="completed" if report.opendss_converged else "failed",
        converged=report.opendss_converged,
        exec_ms=report.execution_time_ms,
        summary={"max_voltage_diff_pu": report.max_voltage_diff_pu, "agreement": report.agreement_within_tolerance},
        detailed=report.model_dump(mode="json"),
        assumptions=report.expected_differences,
        limitations=[],
    )
    db.commit()
    return report.model_dump(mode="json")


@router.post("/architectures/{architecture_id}/scenarios")
def run_scenarios_endpoint(architecture_id: str, req: ScenarioRunRequest = ScenarioRunRequest(), db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, _, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    results = run_operating_scenarios(net, spec, req.scenario_keys)
    return [r.model_dump(mode="json") for r in results]


@router.post("/capacitor-sizing")
def capacitor_sizing_endpoint(active_power_kw: float, initial_pf: float, target_pf: float):
    return calculate_capacitor_compensation(active_power_kw, initial_pf, target_pf).model_dump(mode="json")


# =====================================================================
# OPTIMIZATION
# =====================================================================

@router.post("/projects/{project_id}/optimize")
def optimize_project_endpoint(
    project_id: str,
    req: OptimizeProjectRequest = OptimizeProjectRequest(),
    db: Session = Depends(get_db),
):
    proj = _get_project_or_404(db, project_id)
    spec = _get_latest_spec(db, project_id)
    cands_db = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.project_id == project_id).all()
    if not cands_db:
        raise HTTPException(status_code=400, detail="Generate candidate architectures before running optimization.")

    gen_list: List[GeneratedArchitecture] = []
    id_map: Dict[str, str] = {}  # synthetic arch_id -> DB uuid
    for c in cands_db:
        ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == c.model_version_id).first()
        if not ver:
            continue
        net = ElectricalNetwork.model_validate(ver.canonical_json)
        val = validate_network(net)
        gen_list.append(
            GeneratedArchitecture(
                architecture_id=c.id,
                name=c.name,
                topology_type=c.topology_type,
                network=net,
                validation=val,
                estimated_capex_usd=c.estimated_capex_usd,
                assumptions=c.assumptions_json,
                limitations=c.limitations_json,
                feasibility_status=c.feasibility_status,
                rejection_reason=c.rejection_reason,
            )
        )
        id_map[c.id] = c.id

    opt = run_design_optimization(gen_list, spec, weights=req.weights)

    # Update feasibility status on candidates
    for rc in opt.ranked_candidates:
        db_c = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.id == rc.architecture_id).first()
        if db_c:
            db_c.feasibility_status = "feasible"
            db_c.rejection_reason = None
    for rej in opt.rejected_candidates:
        db_c = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.id == rej.architecture_id).first()
        if db_c:
            db_c.feasibility_status = "infeasible"
            db_c.rejection_reason = "; ".join(rej.constraint_violations)

    run_rec = OptimizationRun(
        project_id=project_id,
        solver_name=opt.solver_name,
        objective_weights_json=opt.weights.model_dump(mode="json"),
        status=opt.status,
        objective_value=opt.objective_value,
        optimality_gap=opt.optimality_gap,
        best_architecture_id=opt.best_architecture_id,
        ranked_candidates_json=[c.model_dump(mode="json") for c in opt.ranked_candidates],
        explanation=opt.explanation,
        execution_time_ms=opt.execution_time_ms,
    )
    db.add(run_rec)
    db.flush()
    proj.status = "optimized" if opt.status == "optimal" else "review_required"
    _log_audit(db, project_id, "optimize_design", "optimization_run", run_rec.id, {
        "best_id": opt.best_architecture_id, "spec_hash": spec.compute_hash(),
        "candidate_versions": {c.id: c.model_version_id for c in cands_db},
    })
    db.commit()
    return opt.model_dump(mode="json")


@router.get("/projects/{project_id}/optimization-runs")
def list_optimization_runs(project_id: str, db: Session = Depends(get_db)):
    _get_project_or_404(db, project_id)
    runs = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.project_id == project_id)
        .order_by(OptimizationRun.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "solver_name": r.solver_name,
            "status": r.status,
            "objective_value": r.objective_value,
            "optimality_gap": r.optimality_gap,
            "best_architecture_id": r.best_architecture_id,
            "ranked_candidates": r.ranked_candidates_json,
            "weights": r.objective_weights_json,
            "explanation": r.explanation,
            "execution_time_ms": r.execution_time_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in runs
    ]


# =====================================================================
# PROOFCHECK VERIFICATION & EVIDENCE
# =====================================================================

@router.post("/architectures/{architecture_id}/verify")
def verify_architecture_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    pc = run_proofcheck(net, spec, estimated_capex_usd=arch.estimated_capex_usd)

    return _store_verification(db, arch, ver, net, spec, pc)


def _store_verification(db, arch, ver, net, spec, pc):
    # Retain previous records for immutable evidence references.
    db.flush()
    db.query(VerificationRecord).filter(
        VerificationRecord.project_id == arch.project_id,
        VerificationRecord.model_version_id == ver.id,
    ).update({"is_stale": True})

    stored_ids: Dict[str, str] = {}
    for rec in pc.records:
        db_rec = VerificationRecord(
            project_id=arch.project_id,
            model_version_id=ver.id,
            requirement_id=rec.requirement_id,
            rule_code=rec.rule_code,
            category=rec.category,
            status=rec.status.value,
            input_model_hash=rec.input_model_hash,
            input_parameters_json=rec.input_parameters,
            calculation_engine=rec.calculation_engine,
            engine_version=rec.engine_version,
            solver_config_json=rec.solver_configuration,
            calculated_value=rec.calculated_value,
            units=rec.units,
            acceptance_threshold=rec.acceptance_threshold,
            tolerance=rec.tolerance,
            numerical_margin=rec.numerical_margin,
            explanation=rec.explanation,
            limitations_json=rec.limitations,
            evidence_hash=rec.evidence_hash,
            is_stale=False,
        )
        db.add(db_rec)
        db.flush()
        stored_ids[rec.rule_code] = db_rec.id

    pkg_dict = build_json_evidence_package(
        project_name=net.name,
        model_version=ver.version_number,
        spec=spec,
        network=net,
        load_flow=None,
        short_circuit=None,
        proofcheck=pc,
    )
    db.add(
        EvidencePackage(
            project_id=arch.project_id,
            model_version_id=ver.id,
            package_hash=pkg_dict["package_hash"],
            summary_counts_json=pc.counts,
            package_json=pkg_dict,
        )
    )
    _log_audit(db, arch.project_id, "run_proofcheck", "model_version", ver.id, {"counts": pc.counts})
    db.commit()

    res = pc.model_dump(mode="json")
    for r in res["records"]:
        r["db_id"] = stored_ids.get(r["rule_code"])
    return res


@router.get("/architectures/{architecture_id}/verification")
def get_architecture_verification(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, _ = _get_arch_and_network(db, architecture_id, user)
    records = (
        db.query(VerificationRecord)
        .filter(
            VerificationRecord.project_id == arch.project_id,
            VerificationRecord.model_version_id == ver.id,
            VerificationRecord.is_stale == False,  # noqa: E712
        )
        .all()
    )
    counts = {s.value: 0 for s in VerificationStatus}
    for r in records:
        counts[r.status] = counts.get(r.status, 0) + 1
    return {
        "architecture_id": arch.id,
        "model_version_id": ver.id,
        "model_hash": ver.model_hash,
        "counts": counts,
        "records": [
            {
                "db_id": r.id,
                "requirement_id": r.requirement_id,
                "rule_code": r.rule_code,
                "category": r.category,
                "status": r.status,
                "input_model_hash": r.input_model_hash,
                "input_parameters": r.input_parameters_json,
                "calculation_engine": r.calculation_engine,
                "engine_version": r.engine_version,
                "calculated_value": r.calculated_value,
                "units": r.units,
                "acceptance_threshold": r.acceptance_threshold,
                "tolerance": r.tolerance,
                "numerical_margin": r.numerical_margin,
                "explanation": r.explanation,
                "limitations": r.limitations_json,
                "evidence_hash": r.evidence_hash,
                "created_at": r.created_at.isoformat(),
            }
            for r in records
        ],
    }


@router.get("/evidence/{evidence_id}")
def get_evidence_record(evidence_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.query(VerificationRecord).filter(VerificationRecord.id == evidence_id).first()
    if not r:
        raise HTTPException(status_code=404, detail=f"Evidence '{evidence_id}' not found.")
    _assert_project_access(_get_project_or_404(db, r.project_id), user)
    return {
        "id": r.id,
        "project_id": r.project_id,
        "model_version_id": r.model_version_id,
        "requirement_id": r.requirement_id,
        "rule_code": r.rule_code,
        "category": r.category,
        "status": r.status,
        "input_model_hash": r.input_model_hash,
        "input_parameters": r.input_parameters_json,
        "calculation_engine": r.calculation_engine,
        "engine_version": r.engine_version,
        "solver_configuration": r.solver_config_json,
        "calculated_value": r.calculated_value,
        "units": r.units,
        "acceptance_threshold": r.acceptance_threshold,
        "tolerance": r.tolerance,
        "numerical_margin": r.numerical_margin,
        "explanation": r.explanation,
        "limitations": r.limitations_json,
        "evidence_hash": r.evidence_hash,
        "is_stale": r.is_stale,
        "created_at": r.created_at.isoformat(),
    }


# =====================================================================
# AUTOMATIC DESIGN REPAIR
# =====================================================================

@router.post("/architectures/{architecture_id}/repair")
def generate_repairs_endpoint(architecture_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    arch, ver, net = _get_arch_and_network(db, architecture_id, user)
    spec = _get_latest_spec(db, arch.project_id)
    repair_out = generate_repair_proposals(net, spec)

    net_model = db.query(NetworkModel).filter(NetworkModel.id == ver.network_model_id).first()
    stored_proposals: List[Dict[str, Any]] = []

    for prop in repair_out.proposals:
        # Store each proposed modification as a temporary model version (active design untouched!)
        prop_ver = _persist_network_version(
            db,
            net_model,
            prop.repaired_network,
            change_summary=f"Repair proposal ({prop.action_type}): {prop.description}",
            parent_version_id=ver.id,
            is_temporary=True,
        )
        rp = RepairProposal(
            project_id=arch.project_id,
            source_model_version_id=ver.id,
            proposed_model_version_id=prop_ver.id,
            violated_rule_code=prop.violated_rule_code,
            target_component_id=prop.target_component_id,
            action_type=prop.action_type,
            description=prop.description,
            engineering_reason=prop.engineering_reason,
            cost_delta_usd=prop.cost_delta_usd,
            revised_capex_usd=prop.revised_capex_usd,
            verification_before_json=prop.before_counts,
            verification_after_json=prop.after_counts,
            simulation_delta_json={
                "spec_hash": spec.compute_hash(),
                "resolved_violation": prop.resolved_violation,
                "all_checks_passed": prop.all_checks_passed,
                "expected_impact": prop.expected_impact,
            },
            status="proposed",
        )
        db.add(rp)
        db.flush()
        stored_proposals.append({
            "id": rp.id,
            "proposal_code": prop.proposal_id,
            "violated_rule_code": rp.violated_rule_code,
            "target_component_id": rp.target_component_id,
            "action_type": rp.action_type,
            "description": rp.description,
            "engineering_reason": rp.engineering_reason,
            "expected_impact": prop.expected_impact,
            "cost_delta_usd": rp.cost_delta_usd,
            "revised_capex_usd": rp.revised_capex_usd,
            "before_counts": rp.verification_before_json,
            "after_counts": rp.verification_after_json,
            "resolved_violation": prop.resolved_violation,
            "all_checks_passed": prop.all_checks_passed,
            "status": rp.status,
            "repaired_proofcheck": prop.repaired_proofcheck.model_dump(mode="json"),
        })

    _log_audit(db, arch.project_id, "generate_repair_proposals", "model_version", ver.id, {"count": len(stored_proposals)})
    db.commit()
    return {
        "source_model_hash": repair_out.source_model_hash,
        "failed_rules": repair_out.failed_rules,
        "recommended_proposal_id": stored_proposals[0]["id"] if stored_proposals else None,
        "proposals": stored_proposals,
        "notes": repair_out.notes,
    }


@router.get("/projects/{project_id}/repair-proposals")
def list_repair_proposals(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _assert_project_access(_get_project_or_404(db, project_id), user)
    props = (
        db.query(RepairProposal)
        .filter(RepairProposal.project_id == project_id)
        .order_by(RepairProposal.created_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "violated_rule_code": p.violated_rule_code,
            "target_component_id": p.target_component_id,
            "action_type": p.action_type,
            "description": p.description,
            "engineering_reason": p.engineering_reason,
            "cost_delta_usd": p.cost_delta_usd,
            "revised_capex_usd": p.revised_capex_usd,
            "before_counts": p.verification_before_json,
            "after_counts": p.verification_after_json,
            "simulation_delta": p.simulation_delta_json,
            "status": p.status,
            "created_at": p.created_at.isoformat(),
        }
        for p in props
    ]


@router.post("/repair-proposals/{proposal_id}/accept")
def accept_repair_proposal(proposal_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    rp = db.query(RepairProposal).filter(RepairProposal.id == proposal_id).first()
    if not rp:
        raise HTTPException(status_code=404, detail=f"Repair proposal '{proposal_id}' not found.")
    proj = _get_project_or_404(db, rp.project_id)
    _assert_project_access(proj, user)
    prop_ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == rp.proposed_model_version_id).first()
    if not prop_ver:
        raise HTTPException(status_code=404, detail="Proposed network version missing.")

    if (rp.status != "proposed" or not prop_ver.is_temporary
            or proj.active_version_id != rp.source_model_version_id
            or rp.simulation_delta_json.get("spec_hash") != _get_latest_spec(db, proj.id).compute_hash()):
        raise HTTPException(409, "Repair superseded. Generate proposals on the current design.")
    _claim_version(db, proj, rp.source_model_version_id)
    _claim_repair(db, rp, "accepted")
    db.query(SimulationRun).filter_by(model_version_id=proj.active_version_id).update({"is_stale": True})
    db.query(VerificationRecord).filter_by(model_version_id=proj.active_version_id).update({"is_stale": True})
    # Promote temporary version to official version & re-verify
    prop_ver.is_temporary = False
    net_model = db.query(NetworkModel).filter(NetworkModel.id == prop_ver.network_model_id).first()
    if net_model:
        net_model.current_version = prop_ver.version_number

    proj.active_version_id = prop_ver.id
    if proj.active_architecture_id:
        arch = db.query(ArchitectureCandidate).filter(ArchitectureCandidate.id == proj.active_architecture_id).first()
        if arch:
            arch.model_version_id = prop_ver.id
            arch.estimated_capex_usd = rp.revised_capex_usd
            arch.feasibility_status = "pending"
            arch.rejection_reason = None

    rp.status = "accepted"
    # Re-run ProofCheck on newly accepted version and persist evidence
    spec = _get_latest_spec(db, proj.id)
    net = ElectricalNetwork.model_validate(prop_ver.canonical_json)
    pc = run_proofcheck(net, spec, estimated_capex_usd=rp.revised_capex_usd)
    proj.status = "verified" if pc.overall_verified else "review_required"
    _log_audit(db, proj.id, "accept_repair_proposal", "repair_proposal", rp.id, {"new_version": prop_ver.version_number})
    _store_verification(db, arch, prop_ver, net, spec, pc)
    return {
        "status": "accepted",
        "active_version_id": prop_ver.id,
        "version_number": prop_ver.version_number,
        "revised_capex_usd": rp.revised_capex_usd,
        "proofcheck": pc.model_dump(mode="json"),
    }


@router.post("/repair-proposals/{proposal_id}/reject")
def reject_repair_proposal(proposal_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    rp = db.query(RepairProposal).filter(RepairProposal.id == proposal_id).first()
    if not rp:
        raise HTTPException(status_code=404, detail=f"Repair proposal '{proposal_id}' not found.")
    _assert_project_access(_get_project_or_404(db, rp.project_id), user)
    _claim_repair(db, rp, "rejected")
    _log_audit(db, rp.project_id, "reject_repair_proposal", "repair_proposal", rp.id)
    db.commit()
    return {"id": rp.id, "status": "rejected"}


# =====================================================================
# REPORTS & EVIDENCE EXPORTS
# =====================================================================

@router.post("/projects/{project_id}/reports")
def create_report(project_id: str, req: ReportExportRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    proj = _get_project_or_404(db, project_id)
    _assert_project_access(proj, user)
    spec = _get_latest_spec(db, project_id)

    arch_id = req.architecture_id or proj.active_architecture_id
    if not arch_id:
        raise HTTPException(status_code=400, detail="Select an architecture before exporting a report.")
    arch, ver, net = _get_arch_and_network(db, arch_id, user)
    if arch.project_id != project_id:
        raise HTTPException(404, "Architecture not found.")

    lf = run_load_flow(net, v_min_override_pu=spec.constraints.v_min_pu, v_max_override_pu=spec.constraints.v_max_pu)
    sc = run_short_circuit(net)
    pc = run_proofcheck(net, spec, estimated_capex_usd=arch.estimated_capex_usd, lf_output=lf, sc_output=sc)
    repairs = [
        {"status": r.status, "description": r.description}
        for r in db.query(RepairProposal).filter(RepairProposal.project_id == project_id).all()
    ]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ext = req.report_format.lower()
    fname = f"circuitproof_{project_id[:8]}_v{ver.version_number}_{ver.model_hash[:8]}_{secrets.token_hex(5)}.{ext}"
    fpath = REPORTS_DIR / fname

    if ext == "pdf":
        generate_pdf_report(fpath, proj.name, ver.version_number, spec, net, lf, sc, pc, repairs)
        rhash = hashlib.sha256(fpath.read_bytes()).hexdigest()
    elif ext == "json":
        pkg = build_json_evidence_package(proj.name, ver.version_number, spec, net, lf, sc, pc, repairs)
        fpath.write_text(json.dumps(pkg, indent=2), encoding="utf-8")
        rhash = pkg["package_hash"]
    elif ext == "csv":
        csv_text = export_verification_csv(pc)
        fpath.write_text(csv_text, encoding="utf-8")
        rhash = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    elif ext == "docx":
        generate_docx_report(fpath, proj.name, ver.version_number, spec, pc)
        rhash = hashlib.sha256(fpath.read_bytes()).hexdigest()
    elif ext == "xlsx":
        generate_xlsx_evidence(fpath, net, pc, lf)
        rhash = hashlib.sha256(fpath.read_bytes()).hexdigest()
    elif ext == "matlab":
        generate_matlab_adapter(fpath, net, pc)
        rhash = hashlib.sha256(fpath.read_bytes()).hexdigest()
    elif ext == "opendss":
        script = generate_opendss_script(net)
        fpath.write_text(script, encoding="utf-8")
        rhash = hashlib.sha256(script.encode("utf-8")).hexdigest()
    elif ext in ("hypersim", "simulink"):
        raise HTTPException(
            status_code=501,
            detail=f"{ext.upper()} export requires a licensed simulator/runtime adapter and is not emulated.",
        )
    else:
        raise HTTPException(status_code=400, detail="Unsupported report format.")

    exp = ReportExport(
        project_id=project_id,
        model_version_id=ver.id,
        report_format=ext,
        file_path=str(fpath),
        report_hash=rhash,
    )
    db.add(exp)
    db.flush()
    _log_audit(db, project_id, "export_report", "report_export", exp.id, {"format": ext})
    db.commit()
    return {
        "id": exp.id,
        "format": ext,
        "file_name": fname,
        "report_hash": rhash,
        "download_url": f"/api/reports/{exp.id}/download",
        "created_at": exp.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/reports")
def list_reports(project_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _assert_project_access(_get_project_or_404(db, project_id), user)
    exps = db.query(ReportExport).filter(ReportExport.project_id == project_id).order_by(ReportExport.created_at.desc()).all()
    return [
        {
            "id": e.id,
            "format": e.report_format,
            "file_name": Path(e.file_path).name,
            "report_hash": e.report_hash,
            "download_url": f"/api/reports/{e.id}/download",
            "created_at": e.created_at.isoformat(),
        }
        for e in exps
    ]


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    exp = db.query(ReportExport).filter(ReportExport.id == report_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Report not found.")
    _assert_project_access(_get_project_or_404(db, exp.project_id), user)
    p = Path(exp.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk.")
    media_types = {"pdf": "application/pdf", "json": "application/json", "csv": "text/csv"}
    return FileResponse(path=p, filename=p.name, media_type=media_types.get(exp.report_format, "application/octet-stream"))


# =====================================================================
# BENCHMARKS & AUDIT LOGS & AI SUMMARY
# =====================================================================

@router.get("/benchmarks/ieee")
def list_ieee_benchmarks():
    return [b.model_dump(mode="json") for b in BENCHMARK_CATALOG]


@router.post("/benchmarks/ieee/{case_id}/cross-validate")
def run_ieee_cross_validation(case_id: str):
    try:
        net = load_ieee_benchmark(case_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    lf = run_load_flow(net)
    cv = run_opendss_cross_validation(net, pandapower_lf=lf)
    return {
        "benchmark": case_id,
        "metadata": next(m.model_dump() for m in BENCHMARK_CATALOG if m.case_id == case_id.strip().lower()),
        "bus_count": len(net.buses),
        "load_flow": lf.model_dump(mode="json"),
        "cross_validation": cv.model_dump(mode="json"),
    }


@router.get("/projects/{project_id}/audit-logs")
def get_project_audit_logs(project_id: str, db: Session = Depends(get_db)):
    _get_project_or_404(db, project_id)
    logs = db.query(AuditLog).filter(AuditLog.project_id == project_id).order_by(AuditLog.created_at.desc()).limit(100).all()
    return [
        {
            "id": log.id,
            "actor": log.actor,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "details": log.details_json,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]


@router.post("/projects/{project_id}/ai-summary")
def ai_summary_endpoint(project_id: str, db: Session = Depends(get_db)):
    proj = _get_project_or_404(db, project_id)
    summary_data = _serialize_project(db, proj)
    model_hash = ""
    if proj.active_version_id:
        ver = db.query(NetworkModelVersion).filter(NetworkModelVersion.id == proj.active_version_id).first()
        if ver:
            model_hash = ver.model_hash
    return explain_engineering_summary({
        "project_name": proj.name,
        "model_hash": model_hash,
        "verification_counts": summary_data["verification_summary"],
        "latest_optimization": summary_data["latest_optimization"],
    })
