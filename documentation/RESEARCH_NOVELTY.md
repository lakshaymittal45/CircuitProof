# CIRCUITPROOF — RESEARCH NOVELTY & METHODOLOGY

## Research Theme
**"Constraint-Driven Electrical Distribution Design Synthesis with Proof-Carrying Verification, Dependency-Aware Validation and Automated Engineering Repair."**

## Four Core Technical Contributions

1. **Engineering Requirements Compiler**: Transforms structured and natural-language industrial facility requirements into a schema-validated, unit-normalized, machine-executable constraint specification (`EngineeringSpecification`), explicitly separating user-provided values from labeled engineering assumptions and flagging missing parameters rather than fabricating defaults.
2. **Automated Electrical Design Synthesis**: Deterministic, constraint-guided generation of industrial distribution architectures (Radial, Single-Bus, Dual-Transformer, Main-Tie-Main, Double-Bus, Generator-Backed, Grid+Solar PV, Grid+PV+BESS) paired with Pyomo/HiGHS discrete optimization and AC power-flow verification.
3. **Proof-Carrying Electrical Design (ProofCheck)**: Separates discrete/topological formal satisfiability (via Z3 SMT solver) from floating-point numerical solver verification (via pandapower & OpenDSS), producing immutable, content-hashed `VerificationEvidence` records with five explicit states (`PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, `PENDING`) enforcing a strict zero false-PASS policy.
4. **Dependency-Aware Verification & Automated Design Repair**: Models parameter-to-evidence provenance as a Directed Acyclic Graph (DAG). Parameter edits trigger fine-grained SHA-256 hash comparison, invalidating only affected downstream evidence while preserving valid independent records, and generating versioned, re-simulated repair proposals for engineer approval.

## Reproducible Research Evaluation
The planned controlled comparison includes a manual design, generated candidates, optimized selection, nominal verification and the reviewed challenge workflow. Current evidence consists of the imported 33-bus case, synthetic test circuits and industrial demonstrations. The five other legacy feeder IDs describe generated circuits. CPIDB and the full comparison remain future work.

See [the focused literature review](LITERATURE_REVIEW.md) for existing methods, the proposed research question and the limits of the evidence. These are candidate contributions for evaluation.
