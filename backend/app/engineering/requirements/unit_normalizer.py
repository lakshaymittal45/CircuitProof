"""Unit normalization utilities for electrical engineering quantities."""

from __future__ import annotations

from typing import Tuple


POWER_TO_MW = {
    "w": 1e-6,
    "kw": 1e-3,
    "mw": 1.0,
    "gw": 1e3,
}

APPARENT_POWER_TO_MVA = {
    "va": 1e-6,
    "kva": 1e-3,
    "mva": 1.0,
}

REACTIVE_POWER_TO_MVAR = {
    "var": 1e-6,
    "kvar": 1e-3,
    "mvar": 1.0,
}

VOLTAGE_TO_KV = {
    "v": 1e-3,
    "kv": 1.0,
}

CURRENT_TO_KA = {
    "a": 1e-3,
    "ka": 1.0,
}

LENGTH_TO_KM = {
    "m": 1e-3,
    "km": 1.0,
    "ft": 0.0003048,
}


def normalize_power_to_mw(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in POWER_TO_MW:
        raise ValueError(f"Unsupported active power unit '{unit}'. Supported: {list(POWER_TO_MW.keys())}")
    return round(value * POWER_TO_MW[u], 9)


def normalize_apparent_power_to_mva(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in APPARENT_POWER_TO_MVA:
        raise ValueError(f"Unsupported apparent power unit '{unit}'. Supported: {list(APPARENT_POWER_TO_MVA.keys())}")
    return round(value * APPARENT_POWER_TO_MVA[u], 9)


def normalize_reactive_power_to_mvar(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in REACTIVE_POWER_TO_MVAR:
        raise ValueError(f"Unsupported reactive power unit '{unit}'. Supported: {list(REACTIVE_POWER_TO_MVAR.keys())}")
    return round(value * REACTIVE_POWER_TO_MVAR[u], 9)


def normalize_voltage_to_kv(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in VOLTAGE_TO_KV:
        raise ValueError(f"Unsupported voltage unit '{unit}'. Supported: {list(VOLTAGE_TO_KV.keys())}")
    return round(value * VOLTAGE_TO_KV[u], 9)


def normalize_current_to_ka(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in CURRENT_TO_KA:
        raise ValueError(f"Unsupported current unit '{unit}'. Supported: {list(CURRENT_TO_KA.keys())}")
    return round(value * CURRENT_TO_KA[u], 9)


def normalize_length_to_km(value: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in LENGTH_TO_KM:
        raise ValueError(f"Unsupported length unit '{unit}'. Supported: {list(LENGTH_TO_KM.keys())}")
    return round(value * LENGTH_TO_KM[u], 9)


def normalize_quantity(value: float, unit: str, quantity_type: str) -> Tuple[float, str]:
    """Normalize a quantity into canonical CircuitProof base units (MW, MVA, MVAr, kV, kA, km)."""
    qt = quantity_type.strip().lower()
    if qt == "active_power":
        return normalize_power_to_mw(value, unit), "MW"
    if qt == "apparent_power":
        return normalize_apparent_power_to_mva(value, unit), "MVA"
    if qt == "reactive_power":
        return normalize_reactive_power_to_mvar(value, unit), "MVAr"
    if qt == "voltage":
        return normalize_voltage_to_kv(value, unit), "kV"
    if qt == "current":
        return normalize_current_to_ka(value, unit), "kA"
    if qt == "length":
        return normalize_length_to_km(value, unit), "km"
    raise ValueError(f"Unknown quantity_type '{quantity_type}'")
