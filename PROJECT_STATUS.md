# CIRCUITPROOF — PROJECT STATUS & DEVELOPMENT LOG

**Last Updated**: 2026-12-30

## Reviewed design changes and repeatable AC challenges

The [technical report](documentation/TECHNICAL_REPORT.md) and [implementation matrix](documentation/IMPLEMENTATION_MATRIX.md) describe the current milestone. Earlier entries below are historical. The [worked example](documentation/ENGINEERING_ADVERSARY.md) links two offline-replayable exports, a diagram workflow and measured limitations.

- Added bounded demand and source-voltage studies with progress, heatmap, numeric counterexamples, replay and up to two independently recalculated overload trials per sample. An approved sample change creates a new model version, runs nominal ProofCheck and repeats the same study. This is a limited local search with explicit approval.
- Linked chat, diagram previews, repair decisions, restoration, evidence invalidation and hourly results to project versions. Updated loading checks in optimization and verification. Corrected the five synthetic feeder descriptions.
- Main backend files include `api/routes.py`, `engineering/adversary.py`, `design_changes.py`, `replay_study.py`, `benchmarks_loader.py`, load flow, protection, verification, optimization and dependency modules, `services/challenge_service.py`, `test_api_integration.py` and `test_design_changes.py`. Ruff cleanup also touched main, canonical model, contingency, requirements, reporting and repair files.
- Frontend work covers App, Layout, DashboardPage, EngineeringOperationsPage, AnalysisResultView, ChallengePage, ChangeReview, the API client, study and project types and ChangeReview tests. Documentation includes the supplied specification, audit, API and storage reference, research notes, engineering method, examples, architecture and current report.
- Final checks passed with 44 pytest tests, 18 Vitest tests, Ruff, TypeScript, production build, the isolated browser workflow and both offline replays. The browser used a test identity. Native OpenDSS emitted a Windows diagnostic. Vite reported large chunks. No live cloud tests or deployment were performed.
- Still open are reliable background job recovery, independent case coverage, licensed integrations, full dynamic studies and confirmation of Firebase key rotation. The next implementation target is engineer-confirmed drawing connectivity. The six-month product is incomplete.

## Diagram and calculation review

- The selected candidate now has linked SVG and 3D views. Browser checks covered transformer selection, linked scrolling, both SVG downloads, CSV export and WebGL rendering on the [industrial fixture](documentation/examples/README.md).
- Series breaker positions are represented in the pandapower adapter and topology validator. Outage submodels discard devices attached to removed equipment.
- The views use automatic routing. Site geometry and manual placement are outside the current drawing model.

## Electrical Diagram Symbols and Authenticated Report Downloads
- Replaced card-only equipment markers in the single-line diagram with inline SVG symbols for AC sources, busbars, transformers, lines/cables, loads, generators, inverters, batteries, capacitors, switches, and circuit breakers. Existing equipment labels and diagram interactions remain.
- Fixed the report-download 401: the UI previously opened protected download URLs in a new tab without the Firebase Bearer token. Downloads now use the authenticated API client, which refreshes the ID token once on 401 and rejects cross-host download URLs.
- Added regression coverage for breaker metadata and authenticated report downloads, including rejection of an external download host.
- Frontend tests: **14 passed**. TypeScript production build passed; Vite reports the existing large-chunk warning.
- Browser visual validation could not run because the Playwright Chromium executable is not installed. No real report download was performed in this check.
- The later diagram review covers visual validation. Firebase Hosting deployment remains deferred.

## Firebase Hosting Preparation (2026-12-20)
- Confirmed frontend is React + TypeScript + Vite in `frontend/`; production command is `npm run build`, output is `frontend/dist`.
- Installed Firebase CLI **15.40.0** globally. CLI currently reports no authorized accounts; browser Google CLI login was opened and requires the owner to complete the flow.
- Added Hosting SPA rewrite configuration in `frontend/firebase.json` and selected project alias `circuitproof` in `frontend/.firebaserc`.
- Existing Firebase Web App values are already in the ignored `frontend/.env.local`; no values were invented or copied into tracked files.
- Added production API URL guidance: set `VITE_API_BASE_URL` to the separately deployed FastAPI API base ending in `/api` before building. No production backend URL is available/configured in this workspace.
- Deployment has **not** been run. First production deployment requires user approval after CLI login and a successful production build with the backend URL configured.
- **Next exact task:** complete Firebase CLI login, configure production `VITE_API_BASE_URL`, build/test from `frontend/`, then request explicit approval before `firebase deploy --only hosting`.

## Firebase Admin Authentication Repair (2026-12-20)
- Located the replacement `circuitproof-firebase.json` in the repository root, verified only its service-account type and project ID metadata, then moved it outside the repository to the user-local secrets directory and configured its absolute path in the ignored root `.env`.
- Added exclusions for Firebase credential JSON files and `secrets/` folders. The credential contents were not displayed or committed.
- Confirmed `firebase-admin` is installed in `backend/.venv`; configured Firebase project ID is `circuitproof`.
- Added a single-instance Firebase Admin initializer that validates the absolute path and credential project, then verifies ID tokens with the SDK (including configurable revoked-token checks).
- Frontend now sends `auth.currentUser.getIdToken()` as a Bearer token, force-refreshes once after HTTP 401, does not reuse localStorage tokens, and waits for backend profile synchronization before showing protected workspace content.
- Root cause: backend auth only recognized an inline JSON credential or ADC, while no credential source was configured; it ignored the service-account path. It also checked `InvalidIdTokenError` before its `ExpiredIdTokenError` subclass, flattening exceptions into an unhelpful generic 401. The frontend sent the session token in the request body rather than the Authorization header.
- Firebase Admin initialized from the configured file; observed project matched `circuitproof`, and repeated initialization reused the same app.
- Backend auth/session/ownership tests: **19 passed, 1 end-to-end engineering demo deselected**. Frontend production build passed and **11 Vitest tests passed**.
- Real Firebase Admin initialization and malformed-token rejection passed using the configured service account. Interactive local Google sign-in and Firebase ID-token verification have now succeeded; live session sync and project listing returned HTTP 200.
- Runtime login troubleshooting: the already-running Uvicorn process still served the old session endpoint requiring a JSON body, causing FastAPI's 422 “body required” response. Restarted it with the updated route; live OpenAPI now shows no request body, an unauthenticated session request returns 401, and `/api/auth/config` reports the Admin credential configured for `circuitproof`.
- Traced the subsequent 500 to the existing SQLite `users` table missing `password_salt` and `password_hash`. Development startup now adds both nullable columns without dropping rows; the live database schema is aligned after restart.
- Fixed frontend API error parsing to consume each response body once; the plain-text error regression test passes.

## Master-Specification Audit

| Area | Status | Evidence / Remaining work |
|---|---|---|
| Professional landing page | Completed | [LandingPage.tsx](frontend/src/features/landing/LandingPage.tsx) provides the product overview and workspace entry flow. |
| Firebase Authentication | Verified locally | Modular Firebase SDK, auth state/persistence, Google popup/redirect fallback, Firebase phone OTP UI, FastAPI Admin token verification, protected routes and owner-scoped projects. Live authenticated session sync and project listing returned HTTP 200. |
| Google login | Adapter completed | Backend verifies Google ID tokens and requires `GOOGLE_OAUTH_CLIENT_ID`; frontend renders Google Identity Services only when configured. |
| Phone OTP | Adapter completed; provider external | Twilio Verify endpoints are implemented; no verification is possible until Twilio credentials are configured. |
| Email/password account creation | Completed | Registration, login, bearer token, profile and sign-out flows are implemented. |
| Persistent projects/conversations | Completed | SQLAlchemy project/message models, APIs, and dashboard composer are implemented. |
| Gemini optional intelligence | Completed (configuration-dependent) | Official SDK integration and deterministic fallback are implemented; numerical claims remain solver-owned. |
| Natural-language requirements | Completed | Regex fallback and Gemini schema-constrained extraction are implemented. |
| Canonical network model | Completed | Versioned Pydantic graph model, component records, hashing and network persistence are implemented. |
| pandapower load-flow, short-circuit, voltage/transformer/cable/protection | Partially completed | Core modules and APIs exist; browser/E2E coverage and final engineering review remain. |
| Architecture generation | Completed | Deterministic candidate topologies, feasibility checks and diagram export exist. |
| Pyomo/HiGHS optimization | Completed | Staged optimization, status reporting and candidate ranking are implemented; infeasible user inputs still need guided UX. |
| OpenDSS cross-validation | Partially completed | Script adapter and API exist; native Windows runtime instability prevents reliable in-process test execution. |
| ProofCheck, repair, DAG invalidation | Completed | Numerical rules, Z3/topology checks, evidence records, invalidation and repair workflow exist. |
| What-if/counterfactual and stress testing | Partially completed | Deterministic operating-scenario module exists; dedicated chat-driven what-if UI/API and full uncertainty scenarios remain. |
| File/PDF/image/DXF upload | Partially completed | Upload, size/type validation and storage exist; PDF/drawing reconstruction and user-confirmed parameter extraction remain. |
| Network drawings | Implemented | Automatic SVG single-line and block views, equipment CSV and interactive 3D topology. |
| PDF/JSON/CSV exports | Completed | Report exporter and download routes are implemented. |
| DOCX/XLSX/MATLAB/OpenDSS/HYPERSIM/Simulink exports | Missing | Export adapters and schemas must be added; proprietary HYPERSIM/Simulink outputs require documented licensing/runtime limitations. |
| ChatGPT-style three-panel workspace | In progress | Conversational center and navigation exist; next milestone adds dedicated project sidebar and collapsible engineering context panel with Simple/Advanced modes. |
| Production authorization review | In progress | JWT/bearer token authentication exists, but owner scoping, provider login and profile flows require final deployment policy and test coverage. |

## Verification Log (2026-12-20)
- Installed `firebase` in the Vite frontend and `firebase-admin` in the FastAPI environment.
- Added Firebase web configuration module, shared auth context, Google popup/redirect sign-in, phone OTP UI, ID-token session exchange, logout and protected route restoration.
- Added Firebase UID/last-login fields and idempotent backend user synchronization.
- Backend suite: **18 passed**. Frontend build passed and **6 Vitest tests passed**.
- Live probe: backend health passed, `/api/auth/config` returned explicit unconfigured state, and `/api/projects` rejected a missing bearer token with HTTP 401.
- Added professional landing page, Google Identity login adapter, Twilio Verify phone-OTP adapter, account/profile endpoints, and backend configuration discovery.
- Restored a real account gate while preserving provider credentials as external deployment configuration rather than fake-login behavior.
- Added the three-panel project workspace shell: project sidebar, conversational center, collapsible engineering context, and Simple/Advanced modes.
- Added real DOCX, XLSX, MATLAB `.m`, and OpenDSS exports; HYPERSIM and Simulink return explicit adapter/licensing limitations instead of fake success.
- Backend suite: **17 passed** including export-format integration coverage; frontend build and **6 Vitest tests passed**.
- Added persistent project-scoped engineering conversation storage (`project_messages`), API endpoints, and dashboard composer. Responses explicitly defer numerical claims to the engineering solvers.
- Backend engineering, optimization, ProofCheck, repair, and property-invariant suites: **15 passed** using `backend\\.venv`.
- OpenDSS is now lazy-loaded so API/module collection does not require the native solver at import time. The installed Windows OpenDSS runtime still terminates the interpreter when its cross-validation test executes; this remains an environment/runtime limitation and is not reported as passed.
- Global `python -m pytest` bypasses the checked-in virtual environment and lacks project dependencies; use `backend\\.venv`.
- Frontend test execution is blocked in this managed sandbox by Node's resolution of `C:\\Users\\mitta`; `frontend/node_modules` is present and should be rerun in a normal local shell.

## Prioritized Next Actions
1. Implement confirmed PDF/DXF/image reconstruction with source-anchored parameter extraction and no engineering-result fabrication.
2. Add chat-driven design modifications, what-if/counterfactual runs, and robust uncertainty/scenario controls.
3. Complete production account authorization tests, isolate OpenDSS in a supported subprocess runtime, and add Playwright E2E coverage.
4. Add licensed HYPERSIM/Simulink adapter interfaces only when the external SDK/runtime and format permissions are available.
**Current Phase**: Phase 10 — Industrial Finish

## Repository Audit Summary
- Initial state: Empty directory (`d:\CircuitProof`), no existing code or git history.
- Toolchain detected: Python 3.11.9, Node.js v20.20.0, npm 11.7.0.
- Strategy: Create clean virtual environment (`backend/.venv`) with pinned/bounded engineering dependencies (`fastapi`, `pydantic`, `sqlalchemy`, `alembic`, `pandapower`, `pyomo`, `highspy`, `z3-solver`, `networkx`, `numpy`, `scipy`, `pandas`, `sympy`, `google-genai`, `reportlab`, `opendssdirect.py`, `pytest`, `hypothesis`) and React/TypeScript/Vite frontend (`@xyflow/react`, `plotly.js-dist-min`, `lucide-react`, `tailwindcss`).

## Development Checklist
- [x] Phase 0: Repository Audit & Initial Architecture Documentation
- [x] Phase 1: Core Engineering Foundation
- [x] Phase 2: Real Electrical Simulation
- [x] Phase 3: Architecture Generation
- [x] Phase 4: Advanced Engineering Analysis
- [x] Phase 5: Optimization Engine
- [x] Phase 6: ProofCheck Verification Engine
- [x] Phase 7: Dependency-Aware Verification
- [x] Phase 8: Automatic Design Repair
- [x] Phase 9: OpenDSS Independent Validation and benchmarks
- [ ] Phase 10: Industrial Finish — Docker and frontend shell added; final browser/E2E automation remains
