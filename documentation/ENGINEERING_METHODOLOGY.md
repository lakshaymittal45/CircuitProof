# CIRCUITPROOF — ENGINEERING METHODOLOGY

## 1. Domain Scope
CircuitProof v1 targets **industrial three-phase electrical distribution system design** (MV/LV industrial facilities, typically 11 kV / 33 kV utility supply stepped down to 415 V / 400 V / 480 V LV distribution, with critical & non-critical loads, diesel/synchronous backup generation, solar PV, BESS, capacitor banks, and protection equipment).

## 2. Electrical Modeling & Simulation
### 2.1 Primary Solver: `pandapower`
- **Power Flow**: Newton-Raphson AC power flow (`runpp`) in per-unit representation using the model base power (100 MVA by default). Convergence (`res_bus` valid only if `net.converged == True`) is strictly enforced; non-converged runs never produce `PASS` verification evidence.
- **Short-Circuit**: Three-phase fault calculations (`pandapower.shortcircuit.calc_sc`) using IEC 60909 options (`case="max"` / `"min"`, `fault="3ph"`). Requires `s_sc_max_mva` / `rx_max` on external grids and `vk_percent` / `vkr_percent` on transformers. Missing fault parameters result in `UNKNOWN` verification status, never silent defaults.
- **Power balance** requires both absolute residuals below 0.001 in MW and MVAr. Grid exchange and generation balance load and losses. See [the study definitions](ENGINEERING_ADVERSARY.md#study-definitions) for voltage, loading and unknown-data rules.

### 2.2 Secondary Cross-Validation Solver: `OpenDSS` (`opendssdirect.py`)
- Canonical `ElectricalNetwork` models are exported to OpenDSS circuit scripts (`New Circuit`, `New Transformer`, `New Line`, `New Load`, `New Generator`, `New Capacitor`) with normalized kV LL, kVA, and per-unit impedances.
- The adapter compares bus voltage magnitudes in pu and active losses in kW. The agreement flag checks both convergence flags and maximum voltage error. Losses are reported separately. Source impedance, transformer representation and switch modeling can differ.

### 2.3 Reactive Power Compensation
Required capacitor bank sizing uses:
$$Q_c = P \cdot (\tan \phi_1 - \tan \phi_2)$$
where $\phi_1 = \arccos(\text{PF}_{\text{initial}})$ and $\phi_2 = \arccos(\text{PF}_{\text{target}})$. Resulting compensation is validated by re-running AC load flow.

### 2.4 Protection Coordination
- Overcurrent IDMT curves per IEC 60255 / IEEE C37.112:
  $$t(I) = \text{TMS} \cdot \frac{k}{(I / I_{\text{pickup}})^\alpha - 1}$$
  (Standard Inverse: $k=0.14, \alpha=0.02$; Very Inverse: $k=13.5, \alpha=1.0$; Extremely Inverse: $k=80.0, \alpha=2.0$).
- Coordination Time Interval (CTI) between downstream primary relay and upstream backup relay verified against minimum CTI (default 0.30 s) at maximum through-fault current.

## 3. Standards Registry & Honest Scope
CircuitProof tracks rules referencing IEC 60364, IEC 60909, IEC 60947, IEC 60255, IEEE C37.112, and IS 732. References identify the intent of individual checks. Edition mapping, clause-level completeness, field data and independent review are still required. Review the inputs, solver and recorded limitations before using any result.

## 4. Candidate selection

The optimizer evaluates generated networks with AC load flow, screens voltage, power balance, thermal loading, budget and the configured N−1 test, then uses Pyomo and HiGHS to select one eligible candidate. The weighted objective combines capital cost in USD, active losses in kW, maximum voltage deviation in percentage points and a reliability penalty. A hard N−1 rejection removes infeasible designs before selection. This limits the interpretation of the penalty. The weights are decision preferences. They do not express a lifecycle cost. The selected candidate still requires ProofCheck, including protection and power factor.

## 5. Reference and scope

The 33-bus test compares all 33 voltage magnitudes against direct pandapower results within 0.00001 pu and active losses within 0.01 kW. It also checks approximate reference values of 0.91309 pu minimum voltage and 202.68 kW active loss. A separate OpenDSS test requires maximum voltage difference below 0.005 pu. The other five feeder cases are synthetic. See [research notes](LITERATURE_REVIEW.md) and [the daily study](examples/Hybrid-study.md) for provenance and assumptions.
