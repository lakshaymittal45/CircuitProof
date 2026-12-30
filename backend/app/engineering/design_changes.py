"""Small, explicit grammar shared by the conversation and the diagram inspector."""

import math
import re

from app.engineering.canonical_model.catalog import get_catalog_by_category
from app.engineering.canonical_model.model import (
    ElectricalNetwork,
    ParameterSource,
    ShuntCapacitor,
)
from app.engineering.network_validation.validator import validate_network

NUMBER = r"(\d+(?:\.\d+)?)"
TARGET = r"([A-Za-z0-9_.:-]+)"
HELP = (
    "Try “increase industrial load by 20%”, “change transformer T1 to 3.15 MVA”, "
    "“set CBL_CRIT to 6 runs” or “add 300 kvar capacitor bank at BUS_LV_MAIN”."
)


def _find(objects, name):
    matches = [o for o in objects if o.id.casefold() == name.casefold()]
    if len(matches) != 1:
        raise ValueError(f"Choose an exact equipment ID. Cannot uniquely identify {name}.")
    return matches[0]


def _catalogue(category, rating, voltage):
    for entry in get_catalog_by_category(category):
        if math.isclose(entry.rated_capacity, rating) and math.isclose(
            entry.voltage_rating_kv, voltage
        ):
            return entry
    raise ValueError(f"No matching illustrative {category} rating at {voltage:g} kV.")


def propose(network: ElectricalNetwork, instruction: str) -> tuple[ElectricalNetwork, float]:
    """Return a fully revalidated copy and incremental illustrative cost in USD."""
    text = " ".join(instruction.strip().rstrip(".").split())
    model = network.model_copy(deep=True)
    cost = 0.0
    scale = re.fullmatch(
        rf"(increase|decrease) (?:the )?(?:industrial |all )?loads?(?: {TARGET})? by {NUMBER}\s*%",
        text,
        re.I,
    )
    tx = re.fullmatch(
        rf"(?:set|change) (?:transformer )?{TARGET} to {NUMBER}\s*(MVA|kVA)", text, re.I
    )
    runs = re.fullmatch(rf"set (?:feeder )?{TARGET} to (\d+) (?:parallel )?runs?", text, re.I)
    bank = re.fullmatch(
        rf"add (?:a )?{NUMBER}\s*kvar capacitor bank (?:at|on) {TARGET}", text, re.I
    )
    if scale:
        direction, target, amount = scale.groups()
        pct = float(amount)
        if not 0 < pct <= 100 or (direction.lower() == "decrease" and pct >= 100):
            raise ValueError("Use a change up to 100% that leaves a positive demand.")
        factor = 1 + pct / 100 * (1 if direction.lower() == "increase" else -1)
        for ld in [_find(model.loads, target)] if target else model.loads:
            if ld.in_service:
                ld.p_mw *= factor
                ld.q_mvar *= factor
                ld.parameter_source = ParameterSource.USER
    elif tx:
        name, rating, unit = tx.groups()
        if re.fullmatch(r"T\d+", name, re.I) and not any(
            t.id.lower() == name.lower() for t in model.transformers
        ):
            name = "TX_" + name[1:]
        item = _find(model.transformers, name)
        entry = _catalogue(
            "transformer", float(rating) * (1000 if unit.lower() == "mva" else 1), item.vn_hv_kv
        )
        data = entry.specifications
        if (
            not math.isclose(data["vn_lv_kv"], item.vn_lv_kv)
            or data["vector_group"] != item.vector_group
        ):
            raise ValueError("Catalogue secondary voltage or vector group does not match.")
        if item.unit_cost_usd is None:
            raise ValueError("The existing transformer needs a cost for a priced substitution.")
        if math.isclose(data["sn_mva"], item.sn_mva):
            raise ValueError("This transformer already has that rating.")
        cost = entry.unit_cost_usd - item.unit_cost_usd
        for key in ("sn_mva", "vk_percent", "vkr_percent", "pfe_kw", "i0_percent", "cooling_type"):
            setattr(item, key, data[key])
        item.name = f"{item.id} ({entry.rated_capacity:g} kVA)"
        item.catalog_code = entry.catalog_code
        item.parameter_source = ParameterSource.CATALOG
        item.unit_cost_usd = entry.unit_cost_usd
    elif runs:
        item = _find(model.cables, runs[1])
        count = int(runs[2])
        if not 1 <= count <= 100 or item.unit_cost_usd is None:
            raise ValueError("Use 1–100 runs on a priced cable.")
        new_cost = round(item.unit_cost_usd * count / item.parallel_runs, 2)
        cost = new_cost - item.unit_cost_usd
        item.unit_cost_usd = new_cost
        item.parallel_runs = count
        item.name = f"{item.id} ({count} parallel runs)"
    elif bank:
        bus = _find(model.buses, bank[2])
        entry = _catalogue("capacitor", float(bank[1]), bus.voltage_level_kv)
        index = 1
        while f"CAP_ADD_{index}" in model.component_map():
            index += 1
        cost = entry.unit_cost_usd
        model.shunt_capacitors.append(
            ShuntCapacitor(
                id=f"CAP_ADD_{index}",
                name=entry.name,
                bus_id=bus.id,
                voltage_level_kv=bus.voltage_level_kv,
                q_mvar=entry.specifications["q_mvar"],
                steps=entry.specifications["steps"],
                step_active=entry.specifications["steps"],
                catalog_code=entry.catalog_code,
                unit_cost_usd=cost,
                parameter_source=ParameterSource.CATALOG,
            )
        )
    else:
        raise ValueError(HELP)
    validated = ElectricalNetwork.model_validate(model.model_dump())
    result = validate_network(validated)
    if not result.is_valid:
        raise ValueError(" ".join(e.message for e in result.errors))
    if validated.compute_model_hash() == network.compute_model_hash():
        raise ValueError("The instruction would leave the model unchanged.")
    return validated, round(cost, 2)


def changes(before: ElectricalNetwork, after: ElectricalNetwork) -> list[dict]:
    left, right = before.component_map(), after.component_map()
    delta = []
    for name in sorted(left.keys() | right.keys()):
        old = left[name].engineering_dict() if name in left else {}
        new = right[name].engineering_dict() if name in right else {}
        for field in sorted(old.keys() | new.keys()):
            if old.get(field) != new.get(field):
                delta.append(
                    {"id": name, "field": field, "before": old.get(field), "after": new.get(field)}
                )
    return delta
