# CIRCUITPROOF — DEVELOPMENT ROADMAP

## Milestones & Acceptance Criteria

| Phase | Scope | Key Modules | Acceptance Gate |
|---|---|---|---|
| **0** | Audit, Repo Setup, Docs | `.gitignore`, `.env.example`, `pyproject.toml`, docs | Clean repo & toolchain verified |
| **1** | Core Foundation | `core/`, `database/`, `models/`, `canonical_model/`, `requirements/`, `network_validation/`, `ai/`, `frontend` shell | Create project, validate & normalize requirements, build & validate canonical model, DB persistence |
| **2** | Electrical Simulation | `load_flow/`, `voltage_analysis/`, `transformer_analysis/`, `cable_analysis/` | Real pandapower AC load flow, power balance, voltage/loading/loss tables & Plotly charts |
| **3** | Architecture Generator | `architecture_generation/`, `equipment_catalog/`, SVG single-line and block drawings | Generate multiple topologies from spec, validate connectivity, compare & visualize SLD |
| **4** | Advanced Analysis | `short_circuit/`, `protection/`, `contingency/` | IEC 60909 3-phase fault, breaker duty, IDMT relay CTI, N-1 contingency |
| **5** | Optimization Engine | `optimization/` (Pyomo + HiGHS) | Staged MILP + AC power-flow verification, Pareto ranking, solver status reporting |
| **6** | ProofCheck Engine | `verification/` (Z3 + numerical rules) | 5-state verification, SHA-256 provenance, immutable evidence records |
| **7** | Dependency Tracking | `dependency_tracking/` (DAG) | Selective invalidation & recomputation on parameter edit |
| **8** | Design Repair | `repair/` | Violation diagnosis, candidate repair generation, temp simulation, human approval |
| **9** | OpenDSS & Benchmarks | `opendss_adapter/`, `benchmarks/` | Imported 33-bus case tested. Original feeder imports and a documented CPIDB remain open. |
| **10** | Industrial Finish | `scenarios/`, `reporting/` (PDF/CSV/JSON), Docker, E2E Playwright, Research scripts | Full end-to-end demo & automated test suite passing |
