"""Illustrative hourly dispatch with independent balanced AC solutions."""
import math
from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.solver import run_load_flow


def wind_fraction(speed: float) -> float:
    if speed < 3 or speed >= 25:
        return 0
    return min(1.0, (speed**3 - 3**3) / (12**3 - 3**3))


def run_day(network: ElectricalNetwork, sun: float = 1, wind: float = 8, demand: float = 1):
    model = network.model_copy(deep=True)
    rows = []
    for hour in range(24):
        # One-hour intervals, sampled at the midpoint. No site weather is inferred.
        t = hour + 0.5
        solar = sun * max(0, math.sin(math.pi * (t - 6) / 12)) if 6 < t < 18 else 0
        speed = wind * (1 + 0.30 * math.cos(math.pi * (t - 4) / 12))
        factor = demand * (0.50 if t < 6 else 0.75 if t < 9 else 0.9 if t < 17 else 1 if t < 22 else 0.65)
        values = {}
        for ld, base in zip(model.loads, network.loads):
            ld.p_mw, ld.q_mvar = base.p_mw * factor, base.q_mvar * factor
            if ld.in_service:
                values[ld.id] = {"kW": ld.p_mw * ld.demand_factor * 1000, "kvar": ld.q_mvar * ld.demand_factor * 1000}
        pv_kw = wind_kw = storage_kw = 0.0
        for sg, base in zip(model.static_generators, network.static_generators):
            if not sg.in_service:
                continue
            if sg.source_kind == "solar_pv":
                sg.p_mw = min(sg.sn_mva, base.p_mw * solar * 0.96)
                pv_kw += sg.p_mw * 1000
            elif sg.source_kind == "wind":
                sg.p_mw = base.p_mw * wind_fraction(speed)
                wind_kw += sg.p_mw * 1000
            values[sg.id] = {"kW": sg.p_mw * 1000}
        for store in model.battery_storages:
            if not store.in_service:
                continue
            eta = math.sqrt(store.round_trip_efficiency)
            capacity = store.max_e_mwh
            energy = capacity * store.soc_percent / 100
            # Positive AC power exports to the bus. Keep a 10% reserve.
            store.p_mw = 0.0
            if 10 <= hour < 16:
                store.p_mw = -min(max(0, -store.min_p_mw), store.sn_mva, max(0, capacity-energy)/eta)
            elif 17 <= hour < 22:
                store.p_mw = min(store.max_p_mw, store.sn_mva, max(0, energy-capacity*0.1)*eta)
            energy -= store.p_mw / eta if store.p_mw > 0 else store.p_mw * eta
            store.soc_percent = min(100, max(0, 100 * energy / capacity))
            storage_kw += store.p_mw * 1000
            values[store.id] = {"kW": store.p_mw * 1000, "SOC %": store.soc_percent, "kWh": energy*1000}
            if store.storage_kind == "pumped_hydro" and store.head_m:
                values[store.id]["m³"] = energy * 3.6e9 / (1000 * 9.80665 * store.head_m)

        lf = run_load_flow(model)
        if not lf.converged or not lf.power_balance:
            raise ValueError(f"Hour {hour:02d} failed: {lf.error_message or 'AC solution unavailable'}")
        balance = lf.power_balance
        violations = []
        for bus in lf.bus_voltages:
            values[bus.bus_id] = {"pu": bus.vm_pu, "degrees": bus.va_degree}
            if not bus.within_limits:
                violations.append(bus.bus_id)
        terminals = {}
        for b in lf.branch_loadings:
            terminals[b.branch_id, b.from_bus_id] = b.i_from_ka * 1000
            terminals[b.branch_id, b.to_bus_id] = b.i_to_ka * 1000
            values[b.branch_id] = {"load %": b.loading_percent, "A": b.i_ka*1000,
                                   "loss kW": b.pl_mw*1000, "drop %": b.voltage_drop_percent}
            if b.overloaded:
                violations.append(b.branch_id)
        for tx in lf.transformer_loadings:
            values[tx.transformer_id] = {"load %": tx.loading_percent, "kVA": tx.s_actual_mva*1000,
                                         "loss kW": tx.pl_mw*1000, "HV kW": tx.p_hv_mw*1000}
            terminals[tx.transformer_id, tx.hv_bus_id] = tx.i_hv_a
            terminals[tx.transformer_id, tx.lv_bus_id] = tx.i_lv_a
            if tx.overloaded:
                violations.append(tx.transformer_id)
        for cb in model.circuit_breakers:
            amps = terminals.get((cb.protected_element_id, cb.bus_id))
            if cb.in_service and amps is not None:
                values[cb.id] = {"A": amps, "rated %": 100 * amps / cb.rated_current_a}
                if amps > cb.rated_current_a:
                    violations.append(cb.id)
        if len(model.grid_sources) == 1 and model.grid_sources[0].in_service:
            values[model.grid_sources[0].id] = {"kW": balance.total_grid_import_mw * 1000,
                                                "kvar": balance.total_grid_import_mvar * 1000}
        voltage = {b.bus_id: b.vm_pu for b in lf.bus_voltages}
        for cap in model.shunt_capacitors:
            if cap.in_service:
                values[cap.id] = {"kvar": cap.q_mvar * 1000 * cap.step_active / cap.steps * voltage[cap.bus_id]**2}
        rows.append(dict(hour=hour, grid=balance.total_grid_import_mw*1000, load=balance.total_load_mw*1000,
                         reactive=balance.total_grid_import_mvar*1000, losses=balance.total_losses_mw*1000,
                         balanced=balance.balanced, pv=pv_kw, wind=wind_kw, storage=storage_kw,
                         speed=speed, irradiance=solar*1000, values=values, violations=violations))
    return rows
