# CIRCUITPROOF — ENGINEERING METHODOLOGY

## 1. Domain Scope
CircuitProof v1 targets **industrial three-phase electrical distribution system design** (MV/LV industrial facilities, typically 11 kV / 33 kV utility supply stepped down to 415 V / 400 V / 480 V LV distribution, with critical & non-critical loads, diesel/synchronous backup generation, solar PV, BESS, capacitor banks, and protection equipment).

## 2. Electrical Modeling & Simulation
### 2.1 Primary Solver: `pandapower`
- **Power Flow**: Newton-Raphson AC power flow (`runpp`) in per-unit representation (`S_base = 100 MVA` internal pandapower default or explicit base). Convergence (`res_bus` valid only if `net.converged == True`) is strictly enforced; non-converged runs never produce `PASS` verification evidence.
- **Short-Circuit**: Three-phase fault calculations (`pandapower.shortcircuit.calc_sc`) using IEC 60909 options (`case="max"` / `"min"`, `fault="3ph"`). Requires `s_sc_max_mva` / `rx_max` on external grids and `vk_percent` / `vkr_percent` on transformers. Missing fault parameters result in `UNKNOWN` verification status, never silent defaults.
- **Power Balance**: Verified independently via $\sum P_{\text{gen}} + P_{\text{grid}} = \sum P_{\text{load}} + P_{\text{loss}}$ within numerical solver tolerance ($10^{-4}$ MW).

### 2.2 Secondary Cross-Validation Solver: `OpenDSS` (`opendssdirect.py`)
- Canonical `ElectricalNetwork` models are exported to OpenDSS circuit scripts (`New Circuit`, `New Transformer`, `New Line`, `New Load`, `New Generator`, `New Capacitor`) with normalized kV LL, kVA, and per-unit impedances.
- Cross-validation reports compare bus voltage magnitudes (pu), branch currents (A), and total system losses (kW/kvar), recording exact solver versions and documenting modeling differences (e.g., constant power load voltage cutoffs `vminpu`/`vmaxpu` in OpenDSS vs pandapower).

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
CircuitProof tracks rules referencing IEC 60364, IEC 60909, IEC 60947, IEC 60255, IEEE C37.112, and IS 732. Every verification certificate explicitly lists:
1. Exact calculation engine & version.
2. Solver configuration & numerical tolerances.
3. Explicit modeling assumptions & limitations.
4. Clear disclaimer that software verification does not constitute statutory or field certification.
