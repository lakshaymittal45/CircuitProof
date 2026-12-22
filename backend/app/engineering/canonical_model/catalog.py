"""Illustrative Industrial Equipment Catalog.

All pre-seeded entries are explicitly marked `is_sample_data=True` so engineers
understand they represent illustrative engineering parameters rather than
proprietary manufacturer guarantees. Users can add custom equipment records.
"""

from __future__ import annotations

from typing import Any, Dict, List
from pydantic import BaseModel


class EquipmentCatalogEntry(BaseModel):
    catalog_code: str
    category: str  # transformer | cable | breaker | generator | capacitor | pv | bess
    name: str
    manufacturer: str = "Illustrative Engineering Catalog"
    is_sample_data: bool = True
    rated_capacity: float
    rated_capacity_unit: str
    voltage_rating_kv: float
    unit_cost_usd: float
    specifications: Dict[str, Any]


ILLUSTRATIVE_EQUIPMENT_CATALOG: List[EquipmentCatalogEntry] = [
    # --- Transformers (11 kV / 0.415 kV, Dyn11, ONAN) ---
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-500",
        category="transformer",
        name="500 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=500.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=24000.0,
        specifications={
            "sn_mva": 0.5, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 4.5, "vkr_percent": 1.1, "pfe_kw": 0.9, "i0_percent": 0.2,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-1000",
        category="transformer",
        name="1000 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=1000.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=38000.0,
        specifications={
            "sn_mva": 1.0, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 5.0, "vkr_percent": 1.0, "pfe_kw": 1.4, "i0_percent": 0.15,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-1250",
        category="transformer",
        name="1250 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=1250.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=45000.0,
        specifications={
            "sn_mva": 1.25, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 6.0, "vkr_percent": 0.95, "pfe_kw": 1.7, "i0_percent": 0.15,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-1600",
        category="transformer",
        name="1600 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=1600.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=54000.0,
        specifications={
            "sn_mva": 1.6, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 6.0, "vkr_percent": 0.9, "pfe_kw": 2.0, "i0_percent": 0.12,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-2000",
        category="transformer",
        name="2000 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=2000.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=66000.0,
        specifications={
            "sn_mva": 2.0, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 6.0, "vkr_percent": 0.85, "pfe_kw": 2.4, "i0_percent": 0.12,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-2500",
        category="transformer",
        name="2500 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=2500.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=79000.0,
        specifications={
            "sn_mva": 2.5, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 6.5, "vkr_percent": 0.8, "pfe_kw": 2.8, "i0_percent": 0.10,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="TX-11-0415-3150",
        category="transformer",
        name="3150 kVA 11/0.415 kV ONAN Distribution Transformer",
        rated_capacity=3150.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=11.0,
        unit_cost_usd=98000.0,
        specifications={
            "sn_mva": 3.15, "vn_hv_kv": 11.0, "vn_lv_kv": 0.415,
            "vk_percent": 7.0, "vkr_percent": 0.78, "pfe_kw": 3.4, "i0_percent": 0.10,
            "vector_group": "Dyn11", "cooling_type": "ONAN",
        },
    ),

    # --- LV XLPE Copper Cables (415 V) ---
    EquipmentCatalogEntry(
        catalog_code="CBL-LV-CU-95",
        category="cable",
        name="4C x 95 mm² Cu XLPE LV Cable",
        rated_capacity=260.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=52.0,  # USD per meter
        specifications={
            "cross_section_mm2": 95.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.247, "x_ohm_per_km": 0.075, "c_nf_per_km": 320.0,
            "base_ampacity_a": 260.0, "short_time_withstand_ka": 13.5,
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="CBL-LV-CU-150",
        category="cable",
        name="4C x 150 mm² Cu XLPE LV Cable",
        rated_capacity=340.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=78.0,
        specifications={
            "cross_section_mm2": 150.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.159, "x_ohm_per_km": 0.073, "c_nf_per_km": 360.0,
            "base_ampacity_a": 340.0, "short_time_withstand_ka": 21.4,
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="CBL-LV-CU-240",
        category="cable",
        name="4C x 240 mm² Cu XLPE LV Cable",
        rated_capacity=465.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=118.0,
        specifications={
            "cross_section_mm2": 240.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.098, "x_ohm_per_km": 0.071, "c_nf_per_km": 410.0,
            "base_ampacity_a": 465.0, "short_time_withstand_ka": 34.3,
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="CBL-LV-CU-300",
        category="cable",
        name="4C x 300 mm² Cu XLPE LV Cable",
        rated_capacity=535.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=148.0,
        specifications={
            "cross_section_mm2": 300.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.079, "x_ohm_per_km": 0.070, "c_nf_per_km": 440.0,
            "base_ampacity_a": 535.0, "short_time_withstand_ka": 42.9,
        },
    ),
    EquipmentCatalogEntry(
        catalog_code="CBL-LV-CU-400",
        category="cable",
        name="1C/4C x 400 mm² Cu XLPE LV Feeder",
        rated_capacity=640.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=195.0,
        specifications={
            "cross_section_mm2": 400.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.061, "x_ohm_per_km": 0.069, "c_nf_per_km": 480.0,
            "base_ampacity_a": 640.0, "short_time_withstand_ka": 57.2,
        },
    ),

    # --- MV XLPE Cable (11 kV) ---
    EquipmentCatalogEntry(
        catalog_code="CBL-MV-CU-185",
        category="cable",
        name="3C x 185 mm² Cu XLPE 11 kV Cable",
        rated_capacity=405.0,
        rated_capacity_unit="A",
        voltage_rating_kv=11.0,
        unit_cost_usd=135.0,
        specifications={
            "cross_section_mm2": 185.0, "conductor_material": "Cu",
            "r_ohm_per_km": 0.128, "x_ohm_per_km": 0.105, "c_nf_per_km": 240.0,
            "base_ampacity_a": 405.0, "short_time_withstand_ka": 26.4,
        },
    ),

    # --- Circuit Breakers ---
    EquipmentCatalogEntry(
        catalog_code="CB-MV-1250-31",
        category="breaker",
        name="11 kV 1250 A / 31.5 kA VCB",
        rated_capacity=1250.0,
        rated_capacity_unit="A",
        voltage_rating_kv=11.0,
        unit_cost_usd=14500.0,
        specifications={"rated_current_a": 1250.0, "breaking_capacity_ka": 31.5, "making_capacity_ka": 80.0},
    ),
    EquipmentCatalogEntry(
        catalog_code="CB-LV-ACB-2500-65",
        category="breaker",
        name="415 V 2500 A / 65 kA ACB",
        rated_capacity=2500.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=8200.0,
        specifications={"rated_current_a": 2500.0, "breaking_capacity_ka": 65.0, "making_capacity_ka": 143.0},
    ),
    EquipmentCatalogEntry(
        catalog_code="CB-LV-ACB-4000-65",
        category="breaker",
        name="415 V 4000 A / 65 kA ACB",
        rated_capacity=4000.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=11800.0,
        specifications={"rated_current_a": 4000.0, "breaking_capacity_ka": 65.0, "making_capacity_ka": 143.0},
    ),
    EquipmentCatalogEntry(
        catalog_code="CB-LV-ACB-5000-100",
        category="breaker",
        name="415 V 5000 A / 100 kA High-Icu ACB",
        rated_capacity=5000.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=16500.0,
        specifications={"rated_current_a": 5000.0, "breaking_capacity_ka": 100.0, "making_capacity_ka": 220.0},
    ),
    EquipmentCatalogEntry(
        catalog_code="CB-LV-ACB-6300-120",
        category="breaker",
        name="415 V 6300 A / 120 kA Heavy-Duty ACB",
        rated_capacity=6300.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=21500.0,
        specifications={"rated_current_a": 6300.0, "breaking_capacity_ka": 120.0, "making_capacity_ka": 264.0},
    ),
    EquipmentCatalogEntry(
        catalog_code="CB-LV-MCCB-1250-50",
        category="breaker",
        name="415 V 1250 A / 50 kA MCCB",
        rated_capacity=1250.0,
        rated_capacity_unit="A",
        voltage_rating_kv=0.415,
        unit_cost_usd=2800.0,
        specifications={"rated_current_a": 1250.0, "breaking_capacity_ka": 50.0, "making_capacity_ka": 105.0},
    ),

    # --- Diesel Backup Generators (415 V) ---
    EquipmentCatalogEntry(
        catalog_code="GEN-LV-1000",
        category="generator",
        name="1000 kVA 415 V Diesel Generator Set",
        rated_capacity=1000.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=0.415,
        unit_cost_usd=145000.0,
        specifications={"sn_mva": 1.0, "p_mw": 0.8, "cos_phi": 0.8, "xd_ss_pu": 0.14, "rd_ss_pu": 0.02},
    ),
    EquipmentCatalogEntry(
        catalog_code="GEN-LV-1500",
        category="generator",
        name="1500 kVA 415 V Diesel Generator Set",
        rated_capacity=1500.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=0.415,
        unit_cost_usd=195000.0,
        specifications={"sn_mva": 1.5, "p_mw": 1.2, "cos_phi": 0.8, "xd_ss_pu": 0.14, "rd_ss_pu": 0.02},
    ),
    EquipmentCatalogEntry(
        catalog_code="GEN-LV-2500",
        category="generator",
        name="2500 kVA 415 V Diesel Generator Set",
        rated_capacity=2500.0,
        rated_capacity_unit="kVA",
        voltage_rating_kv=0.415,
        unit_cost_usd=290000.0,
        specifications={"sn_mva": 2.5, "p_mw": 2.0, "cos_phi": 0.8, "xd_ss_pu": 0.14, "rd_ss_pu": 0.02},
    ),

    # --- Capacitor Bank ---
    EquipmentCatalogEntry(
        catalog_code="CAP-LV-300",
        category="capacitor",
        name="300 kvar 415 V Detuned APFC Capacitor Bank",
        rated_capacity=300.0,
        rated_capacity_unit="kvar",
        voltage_rating_kv=0.415,
        unit_cost_usd=9500.0,
        specifications={"q_mvar": 0.30, "steps": 6},
    ),
    EquipmentCatalogEntry(
        catalog_code="CAP-LV-500",
        category="capacitor",
        name="500 kvar 415 V Detuned APFC Capacitor Bank",
        rated_capacity=500.0,
        rated_capacity_unit="kvar",
        voltage_rating_kv=0.415,
        unit_cost_usd=14200.0,
        specifications={"q_mvar": 0.50, "steps": 10},
    ),
]


def get_catalog_by_category(category: str) -> List[EquipmentCatalogEntry]:
    return [item for item in ILLUSTRATIVE_EQUIPMENT_CATALOG if item.category == category]
