# CircuitProof Research Decisions

## Decision record 2026-12-20

1. **Solver authority**: Gemini and chat interfaces may extract or explain requirements but must not fabricate numerical engineering results or approve designs.
2. **Zero false-PASS policy**: Verification remains `FAIL`, `UNKNOWN`, `PENDING`, or `NOT_APPLICABLE` unless a real calculation satisfies the corresponding predicate.
3. **Canonical state**: All generated and edited designs converge on a versioned `ElectricalNetwork` model with deterministic model hashing.
4. **Independent cross-validation**: pandapower is the primary solver; OpenDSS is an optional independent cross-check and must report its own convergence and modeling limitations.
5. **External authentication adapters**: Google and phone identity providers remain optional adapters. Missing provider credentials produce explicit configuration errors rather than simulated success.
6. **Repair workflow**: Repairs are temporary candidate mutations that require simulation and re-verification before engineer acceptance.
7. **External export adapters**: DOCX, XLSX, MATLAB `.m`, and OpenDSS exports are reproducible adapters from stored canonical/evidence state. HYPERSIM and Simulink remain explicit 501 boundaries until licensed SDKs or documented vendor formats are available.
8. **Diagram notation**: Single-line diagrams use recognizable SVG electrical symbols selected from canonical equipment types; symbols remain presentation-only, while engineering behavior is determined by the canonical model and solver outputs.
