# Project workflow API

FastAPI serves the routes under `/api`. See the running service's `/docs` for the complete generated schema. Send the signed-in user's Firebase ID token as a Bearer token over the configured protected connection. The server resolves the owner from that identity. Scope all identifiers to the current project. The examples below omit credentials.

## Study and review

Let P denote `/api/projects/{project_id}`. Generate and select an architecture before starting. Study indices are zero-based in the API and one-based on the page. Iterate by the explicit points array because the heatmap sorts axes for readability.

| Method and path | Purpose |
| --- | --- |
| GET P/requirements, GET P/network | Read the current compiled requirements and active version. |
| GET P/network/versions | Find earlier snapshots and the network they belong to. |
| POST P/challenges | Submit the bounds object below. HTTP 202 returns an id. |
| GET P/challenges | Most recent 50 study summaries with status, counts, version and current flag. |
| GET P/challenges/{id} | Poll until completed or failed. Read cases, input configuration and canonical snapshot. |
| POST P/challenges/{id}/replay/{index} | Recompute a saved sample and trials against their original model. Returns matches, case and reference. |
| POST P/messages | Submit content alone, add a run and index for a sample, or supply a restore_id for an earlier version. Returns user and assistant messages. |
| GET P/messages | Read saved conversations and review decisions. |
| POST P/messages/{assistant_id}/approve or /reject | Decide one pending proposal. An approval returns the revised version and nominal check counts. A sample-based approval includes repeat_id. |
| GET P/export | Retrieve a JSON snapshot including requirements, versions, messages, daily studies, challenge runs and verification history. |

Example bounds

```json
{"minimum_load_pct":80,"maximum_load_pct":120,"voltage_delta_pu":0.07,"samples":3}
```

Example review request for the seventh point of that grid

```json
{"content":"set CBL_NONCRIT to 6 runs","run_id":"replace-with-study-id","case_index":6}
```

A message can succeed with no actionable review. Inspect the assistant response for unsupported instructions, readings and inconclusive previews. An unavailable study or sample returns 404. Outdated approvals or replay inputs return 409. Invalid study bounds or inconsistent references return 422. Retrieve the latest project and preview again after a conflict.

## Associated calculations

Use `POST /api/architectures/{id}/daily-study?sun=0.8&wind=7&demand=1` for the synthetic 24-hour AC study. It returns the hourly rows and persists successful runs. The sun and demand parameters are multipliers and wind is in m/s. This endpoint remains synchronous.

The separate repair workflow uses `POST /api/architectures/{id}/repair` followed by `POST /api/repair-proposals/{proposal_id}/accept` or `/reject`. Inspect current results at `GET /api/architectures/{id}/verification`. Approval of a reviewed message and acceptance of a repair are distinct decisions.

The legacy route `GET /api/benchmarks/ieee` now reports provenance. Only `ieee_33` uses the imported case. The cross-validation endpoint is `POST /api/benchmarks/ieee/{case_id}/cross-validate`. It requires a working native OpenDSS runtime.

## Storage and versioning

The authoritative schema is [db_models.py](../backend/app/models/db_models.py). The milestone reuses its columns.

- Project tracks its owner and selected architecture and version. NetworkModelVersion stores canonical_json. EngineeringRequirementRecord keeps the specification and hash. Approvals check the selected architecture, version, requirement and model hashes, cost basis and pending decision before saving.
- ProjectMessage metadata_json stores the reviewed measurements, changes and proposed model. A decision retains the review. Approval creates a new model version and audit entry. Restoring a prior version also appends a new version.
- SimulationRun binds the project, version, model hash, engine and solver_config_json. SimulationResult holds counts and detailed samples. The configuration records the sweep points and requirements. Daily profiles retain their three controls and limits. Partial sweeps can be inspected.
- VerificationRecord stores each rule outcome. EvidencePackage stores the nominal package. The revision graph uses DependencyEdge. Requirement changes mark previous simulation and verification records stale. A fresh nominal verification supersedes earlier current records on the same version. Historical evidence stays available.
- AuditLog records decisions and study actions. Optimization logs now include the requirements hash and the candidate-to-version mapping. A historical optimization recommendation needs a new optimization after a change.
- Persisted evidence supports review. The database has no independent signing authority, durable job scheduler or automatic migration for a future study schema.
