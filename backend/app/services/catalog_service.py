"""Database seeding for Equipment Catalog and Standards Registry."""

from __future__ import annotations

from typing import Dict, List
from sqlalchemy.orm import Session

from app.engineering.canonical_model.catalog import ILLUSTRATIVE_EQUIPMENT_CATALOG
from app.engineering.verification.proofcheck import RULE_REGISTRY
from app.models.db_models import EquipmentCatalogItemRecord, VerificationRuleRecord


STANDARDS_REGISTRY: List[Dict[str, str]] = [
    {
        "standard_id": "IEC 60364",
        "edition": "Series (5-52 / 1)",
        "scope": "Low-voltage electrical installations — cable current-carrying capacity, voltage drop, and topology energization.",
        "status": "partial_rule_coverage",
    },
    {
        "standard_id": "IEC 60909",
        "edition": "2016 (pandapower implementation)",
        "scope": "Short-circuit currents in three-phase AC systems (max/min symmetrical 3-phase faults).",
        "status": "partial_3ph_only",
    },
    {
        "standard_id": "IEC 60947-2",
        "edition": "Low-voltage switchgear & controlgear",
        "scope": "Circuit-breaker breaking capacity Icu vs bus short-circuit Ik''.",
        "status": "implemented_duty_check",
    },
    {
        "standard_id": "IEC 60255 / IEEE C37.112",
        "edition": "IDMT Overcurrent Curves",
        "scope": "Inverse definite minimum time overcurrent relay selectivity and CTI verification.",
        "status": "implemented_idmt",
    },
    {
        "standard_id": "IS 732",
        "edition": "Code of Practice for Electrical Wiring Installations",
        "scope": "Indian Standard reference for LV industrial distribution & voltage drop guidance.",
        "status": "referenced",
    },
]


def seed_reference_data(db: Session) -> None:
    """Idempotently seed illustrative equipment catalog and ProofCheck rule registry."""
    existing_codes = {
        row[0] for row in db.query(EquipmentCatalogItemRecord.catalog_code).all()
    }
    for entry in ILLUSTRATIVE_EQUIPMENT_CATALOG:
        if entry.catalog_code not in existing_codes:
            db.add(
                EquipmentCatalogItemRecord(
                    catalog_code=entry.catalog_code,
                    category=entry.category,
                    name=entry.name,
                    manufacturer=entry.manufacturer,
                    is_sample_data=entry.is_sample_data,
                    rated_capacity=entry.rated_capacity,
                    rated_capacity_unit=entry.rated_capacity_unit,
                    voltage_rating_kv=entry.voltage_rating_kv,
                    unit_cost_usd=entry.unit_cost_usd,
                    specifications_json=entry.specifications,
                )
            )

    existing_rules = {
        row[0] for row in db.query(VerificationRuleRecord.rule_code).all()
    }
    for rule in RULE_REGISTRY:
        if rule.rule_code not in existing_rules:
            db.add(
                VerificationRuleRecord(
                    rule_code=rule.rule_code,
                    category=rule.category,
                    title=rule.title,
                    standard_id=rule.standard_id,
                    standard_clause=rule.standard_clause,
                    mathematical_condition=rule.mathematical_condition,
                    required_inputs_json=rule.required_inputs,
                    implementation_status="implemented",
                )
            )
    db.commit()
