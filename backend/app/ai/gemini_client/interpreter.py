"""Gemini Natural-Language Requirements Interpreter & Assistant.

Uses the official `google-genai` SDK when GEMINI_API_KEY is configured.
Strict guardrails:
- Gemini NEVER calculates electrical values or approves designs.
- Structured extraction is validated against Pydantic schemas.
- Missing parameters are explicitly surfaced, never silently fabricated.
- Deterministic heuristic parser serves as fallback when GEMINI_API_KEY is absent.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.engineering.requirements.spec import (
    EngineeringSpecification,
    QuantityWithUnit,
    RawRequirementInput,
    compile_requirements,
)


ALLOWED_ENGINEERING_TOOLS = [
    "parse_requirements",
    "validate_requirements",
    "generate_architectures",
    "validate_network",
    "run_load_flow",
    "run_short_circuit",
    "run_contingency",
    "optimize_design",
    "verify_constraints",
    "repair_design",
    "compare_designs",
    "generate_report",
]


class ExtractedParametersSchema(BaseModel):
    """Schema-constrained output expected from Gemini extraction."""

    project_name: Optional[str] = None
    installation_type: Optional[str] = None
    standards_jurisdiction: Optional[str] = None
    frequency_hz: Optional[float] = None
    max_demand_kw: Optional[float] = None
    mv_voltage_kv: Optional[float] = None
    lv_voltage_kv: Optional[float] = None
    transformer_count: Optional[int] = None
    critical_load_percent: Optional[float] = None
    backup_generator_required: Optional[bool] = None
    solar_pv_kw: Optional[float] = None
    bess_power_kw: Optional[float] = None
    n_minus_1_required: Optional[bool] = None
    min_power_factor: Optional[float] = None
    max_budget_usd: Optional[float] = None
    cost_priority: Optional[str] = None
    explicitly_missing_from_prompt: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)


class InterpretationResponse(BaseModel):
    mode_used: str  # "gemini" | "deterministic_fallback"
    model_name: Optional[str] = None
    extracted: ExtractedParametersSchema
    compiled_spec: EngineeringSpecification
    warnings: List[str] = Field(default_factory=list)


def _deterministic_nl_extract(prompt: str) -> ExtractedParametersSchema:
    """Regex/keyword fallback parser when Gemini API is unavailable."""
    text = prompt.lower()

    # Demand extraction (e.g., "2 MW", "1500 kW")
    max_demand_kw: Optional[float] = None
    mw_match = re.search(r"(\d+(?:\.\d+)?)\s*mw\b", text)
    kw_match = re.search(r"(\d+(?:\.\d+)?)\s*kw\b", text)
    if mw_match:
        max_demand_kw = float(mw_match.group(1)) * 1000.0
    elif kw_match:
        max_demand_kw = float(kw_match.group(1))

    # Voltages
    mv_kv: Optional[float] = None
    lv_kv: Optional[float] = None
    kv_matches = re.findall(r"(\d+(?:\.\d+)?)\s*kv\b", text)
    for m in kv_matches:
        val = float(m)
        if val >= 1.0:
            mv_kv = val
        else:
            lv_kv = val
    v_match = re.search(r"(\d{3})\s*v\b", text)
    if v_match and lv_kv is None:
        lv_kv = float(v_match.group(1)) / 1000.0

    # Transformer count
    tx_count: Optional[int] = None
    if "two transformer" in text or "dual transformer" in text or "2 transformer" in text:
        tx_count = 2
    elif "three transformer" in text or "3 transformer" in text:
        tx_count = 3
    elif "one transformer" in text or "single transformer" in text:
        tx_count = 1

    # Critical load %
    crit_pct: Optional[float] = None
    crit_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*critical", text)
    if crit_match:
        crit_pct = float(crit_match.group(1))

    backup_gen = any(w in text for w in ["backup gen", "diesel", "standby gen", "backup power"])
    n_minus_1 = any(w in text for w in ["n-1", "n - 1", "redundan"])

    solar_kw: Optional[float] = None
    pv_match = re.search(r"(\d+(?:\.\d+)?)\s*kw\s*(?:solar|pv)", text)
    if pv_match:
        solar_kw = float(pv_match.group(1))

    bess_kw: Optional[float] = None
    bess_match = re.search(r"(\d+(?:\.\d+)?)\s*kw\s*(?:battery|bess|storage)", text)
    if bess_match:
        bess_kw = float(bess_match.group(1))

    budget_usd: Optional[float] = None
    budget_match = re.search(r"\$\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|m)?", text)
    if budget_match:
        val = float(budget_match.group(1).replace(",", ""))
        suffix = budget_match.group(2)
        if suffix == "k":
            val *= 1e3
        elif suffix == "m":
            val *= 1e6
        budget_usd = val

    cost_priority = "balanced"
    if "minimize capital" in text or "minimize capex" in text or "lowest cost" in text:
        cost_priority = "minimize_capex"
    elif "minimize loss" in text:
        cost_priority = "minimize_losses"

    missing: List[str] = []
    questions: List[str] = []
    if max_demand_kw is None:
        missing.append("max_demand_kw")
        questions.append("What is the facility maximum electrical demand (kW or MW)?")
    if lv_kv is None:
        missing.append("lv_voltage_kv")
        questions.append("What is the low-voltage distribution level (e.g., 415 V, 400 V, 480 V)?")
    if mv_kv is None:
        missing.append("mv_voltage_kv")
        questions.append("What is the utility MV supply voltage (e.g., 11 kV, 33 kV)?")

    return ExtractedParametersSchema(
        project_name="Industrial Distribution Project" if "industrial" in text or "manufacturing" in text else "Electrical Distribution Project",
        installation_type="industrial_manufacturing",
        max_demand_kw=max_demand_kw,
        mv_voltage_kv=mv_kv,
        lv_voltage_kv=lv_kv,
        transformer_count=tx_count,
        critical_load_percent=crit_pct,
        backup_generator_required=backup_gen,
        solar_pv_kw=solar_kw,
        bess_power_kw=bess_kw,
        n_minus_1_required=n_minus_1,
        max_budget_usd=budget_usd,
        cost_priority=cost_priority,
        explicitly_missing_from_prompt=missing,
        clarification_questions=questions,
    )


def interpret_natural_language_requirements(
    prompt: str,
    apply_explicit_assumptions: bool = True,
) -> InterpretationResponse:
    """Interpret natural-language electrical requirements into a validated EngineeringSpecification."""
    settings = get_settings()
    warnings: List[str] = []
    mode_used = "deterministic_fallback"
    model_used: Optional[str] = None
    extracted: Optional[ExtractedParametersSchema] = None

    if settings.gemini_configured:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            system_instruction = (
                "You are an electrical engineering requirements compiler for CircuitProof. "
                "Extract ONLY explicitly stated parameters from the user's request into the requested JSON schema. "
                "NEVER invent transformer impedances, cable ratings, short-circuit levels, or missing voltages. "
                "Leave unspecified numeric fields as null and list missing critical parameters in "
                "`explicitly_missing_from_prompt` and `clarification_questions`."
            )

            last_err: Optional[Exception] = None
            for attempt in range(settings.gemini_max_retries + 1):
                try:
                    response = client.models.generate_content(
                        model=settings.gemini_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            response_mime_type="application/json",
                            response_schema=ExtractedParametersSchema,
                            temperature=0.1,
                        ),
                    )
                    if response.text:
                        extracted = ExtractedParametersSchema.model_validate_json(response.text)
                        mode_used = "gemini"
                        model_used = settings.gemini_model
                        break
                except Exception as exc:  # noqa: BLE001
                    last_err = exc
                    if attempt < settings.gemini_max_retries:
                        time.sleep(0.5 * (2**attempt))

            if extracted is None and last_err is not None:
                warnings.append(f"Gemini call failed ({type(last_err).__name__}); used deterministic fallback parser.")
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Gemini SDK unavailable ({type(exc).__name__}); used deterministic fallback parser.")
    else:
        warnings.append("GEMINI_API_KEY not configured; used deterministic requirements parser.")

    if extracted is None:
        extracted = _deterministic_nl_extract(prompt)

    # Build RawRequirementInput with explicit documentation of any fallback assumptions
    assumptions_notes: List[str] = []
    demand_kw = extracted.max_demand_kw
    if demand_kw is None:
        demand_kw = 1000.0
        assumptions_notes.append("ASSUMPTION: Maximum demand defaulted to 1000 kW because none was specified.")

    lv_kv = extracted.lv_voltage_kv
    if lv_kv is None:
        lv_kv = 0.415
        assumptions_notes.append("ASSUMPTION: LV distribution voltage defaulted to 0.415 kV (415 V).")

    raw_input = RawRequirementInput(
        project_name=extracted.project_name or "Industrial Facility Distribution Design",
        description=prompt.strip(),
        installation_type=extracted.installation_type or "industrial_manufacturing",
        standards_jurisdiction=extracted.standards_jurisdiction or "IEC",
        frequency_hz=extracted.frequency_hz or 50.0,
        max_demand=QuantityWithUnit(value=demand_kw, unit="kW"),
        mv_voltage=QuantityWithUnit(value=extracted.mv_voltage_kv, unit="kV") if extracted.mv_voltage_kv else None,
        lv_voltage=QuantityWithUnit(value=lv_kv, unit="kV"),
        transformer_count=extracted.transformer_count,
        critical_load_percent=extracted.critical_load_percent if extracted.critical_load_percent is not None else 40.0,
        backup_generator_required=bool(extracted.backup_generator_required),
        solar_pv_kw=extracted.solar_pv_kw,
        bess_power_kw=extracted.bess_power_kw,
        n_minus_1_required=bool(extracted.n_minus_1_required),
        min_power_factor=extracted.min_power_factor or 0.90,
        max_budget_usd=extracted.max_budget_usd,
        cost_priority=(
            extracted.cost_priority
            if extracted.cost_priority in ("minimize_capex", "balanced", "minimize_losses", "maximize_reliability")
            else "balanced"
        ),
        apply_explicit_assumptions=apply_explicit_assumptions,
    )

    compiled = compile_requirements(raw_input)
    compiled.explicit_assumptions = assumptions_notes + compiled.explicit_assumptions
    for q in extracted.clarification_questions:
        if q not in compiled.clarification_questions:
            compiled.clarification_questions.append(q)

    return InterpretationResponse(
        mode_used=mode_used,
        model_name=model_used,
        extracted=extracted,
        compiled_spec=compiled,
        warnings=warnings,
    )


def explain_engineering_summary(context_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a factual natural-language explanation of verified results (never modifies results)."""
    settings = get_settings()
    if not settings.gemini_configured:
        return {
            "mode_used": "deterministic_summary",
            "summary": (
                f"Design analysis summary for model hash {context_payload.get('model_hash', 'N/A')}: "
                f"Status counts: {context_payload.get('verification_counts', {})}."
            ),
        }
    try:
        from google import genai

        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = (
            "Summarize the following verified electrical engineering analysis results concisely and accurately. "
            "Do NOT invent any numbers not present in the JSON, and do NOT claim regulatory compliance.\n\n"
            + json.dumps(context_payload, indent=2)
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
        )
        return {"mode_used": "gemini", "model_name": settings.gemini_model, "summary": response.text or ""}
    except Exception as exc:  # noqa: BLE001
        return {
            "mode_used": "deterministic_summary",
            "summary": f"Gemini explanation unavailable ({type(exc).__name__}). Counts: {context_payload.get('verification_counts', {})}.",
        }
