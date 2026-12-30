# CIRCUITPROOF — SYSTEM ARCHITECTURE

## 1. Architectural Philosophy

**AI proposes, engineering solvers calculate, optimization searches, verification evaluates, and evidence records what has actually been established.**

CircuitProof is organized around a single canonical, versioned electrical network model (`G = (V, E)`) stored in a relational database with strict version tracking, content hashing, and a directed acyclic dependency graph (DAG) for evidence invalidation.

## 2. High-Level Pipeline

```
Engineer Input (Structured Form or Natural Language)
    |
    v
Gemini Requirements Interpreter (Optional, Schema-Constrained)
    |
    v
Requirements Validation & Unit Normalization
    |
    v
Canonical Electrical Network Model (G = (V, E), versioned & hashed)
    |
    v
Architecture Generation Engine (Deterministic Templates + Constraints)
    |
    v
Electrical Computation Engine (pandapower primary; OpenDSS independent cross-validation)
    |
    v
Optimization Engine (Pyomo + HiGHS MILP/staged nonlinear evaluation)
    |
    v
ProofCheck Verification Engine (Z3 discrete/logical + numerical tolerance checks)
    |
    v
Dependency-Aware Evidence Graph (DAG invalidation & selective recomputation)
    |
    v
Design Repair Engine (Violation diagnosis, candidate mutations, temporary versions)
    |
    v
Reverification & Engineering Report / Evidence Package (PDF, JSON, CSV, SVG/PNG)
```

## 3. Module Boundaries

- **`backend/app/engineering/canonical_model/`**: Typed Pydantic/domain graph model (`ElectricalNetwork`, `Bus`, `GridSource`, `Generator`, `Transformer`, `Cable`, `Line`, `Load`, `StaticGenerator`, `BatteryStorage`, `ShuntCapacitor`, `Switch`, `CircuitBreaker`, `ProtectionRelay`, `NetworkConnection`, `EquipmentCatalogItem`). Includes deterministic SHA-256 content hashing and schema versioning.
- **`backend/app/engineering/requirements/`**: Structured engineering specification schemas, unit normalization (kW/MW, kV/V, kVA/MVA, A, Hz, Ohms, pu), validation, and assumption tracking.
- **`backend/app/engineering/network_validation/`**: Topology graph checks (NetworkX), voltage level compatibility, transformer winding compatibility, energized supply paths, and parameter completeness.
- **`backend/app/engineering/architecture_generation/`**: Pluggable deterministic topology generators (Radial, Single-Bus, Dual-Transformer, Main-Tie-Main, Double-Bus, Generator-Backed, Grid+Solar PV, Battery-Supported).
- **`backend/app/engineering/load_flow/`**: `pandapower` AC power flow (Newton-Raphson & Backward-Forward Sweep), voltage profiles, branch/transformer loading, losses, power balance verification.
- **`backend/app/engineering/short_circuit/`**: `pandapower` IEC 60909 three-phase max/min fault calculations and breaker interrupting duty evaluation.
- **`backend/app/engineering/voltage_analysis/`, `transformer_analysis/`, `cable_analysis/`**: Dedicated domain evaluators for voltage drop, transformer parallel compatibility/loading, cable thermal derating, and capacitor bank reactive compensation (`Q_c = P(tan φ1 - tan φ2)`).
- **`backend/app/engineering/protection/`**: Overcurrent relay coordination (IEC 60255 / IEEE C37.112 IDMT curves), primary/backup selectivity, and coordination time interval (CTI) checks.
- **`backend/app/engineering/contingency/`**: Deterministic N-1 outage simulations (transformer, feeder, source, generator loss) and critical load survivability checks.
- **`backend/app/engineering/opendss_adapter/`**: Independent model exporter/runner using `opendssdirect.py` / `dss-python` for cross-solver validation on the imported 33-bus model and selected industrial examples.
- **`backend/app/engineering/optimization/`**: Staged Pyomo + HiGHS optimization for equipment sizing, topology selection, CAPEX + loss + reliability objective evaluation.
- **`backend/app/engineering/verification/`**: ProofCheck verification engine with Z3 discrete/topological checks, numerical constraint evaluation, and immutable evidence records (`PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, `PENDING`).
- **`backend/app/engineering/dependency_tracking/`**: Directed acyclic graph (DAG) linking component parameter hashes to simulation and verification nodes for selective invalidation.
- **`backend/app/engineering/repair/`**: Violation root-cause mapper, corrective proposal generator, isolated temporary model verification, and engineer approval workflow.
- **`backend/app/engineering/reporting/`**: Reproducible PDF, JSON, CSV report and verification evidence package generator.
- **`backend/app/ai/`**: Optional Google Gemini client (`google-genai` SDK) with strict function allowlist, schema validation, and graceful degradation.
- **`frontend/`**: React + TypeScript + Vite + Tailwind CSS + ELK-routed SVG drawings and Three.js network view + Plotly.js engineering charts.

## Reviewed changes and AC studies

The React dashboard, drawing inspector, version history and Engineering Adversary use the project message API. The deterministic parser in `engineering/design_changes.py` operates on a copy. The server persists previews with source hashes. Approval checks the active version, recomputes the dependency changes and stores nominal verification before returning. Independent reviews against the prior version become historical.

`engineering/adversary.py` defines the point grid, checks and overload trials. `services/challenge_service.py` calculates each sample with a separate SQLAlchemy session and persists progress. `engineering/replay_study.py` provides offline reproduction from an exported study. The [API and storage reference](API_DOCUMENTATION.md) describes transaction boundaries and identifiers.
