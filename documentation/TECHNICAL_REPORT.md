# Technical review · 30 December 2026

## Result

The existing application now connects a bounded operating-point study to change preview, engineer approval, nominal verification and repetition of the original study. The [implementation matrix](IMPLEMENTATION_MATRIX.md) maps the supplied specification to the repository. This increment satisfies a subset of the signature demonstration. Full product acceptance remains open.

The [worked example](ENGINEERING_ADVERSARY.md) contains both model versions and measurements. At 120% of modeled demand with nominal source voltage, a sixth parallel cable run reduced simulated noncritical feeder loading from 91.12% to 75.62%. The model price increased by USD 23,400. The repeat still produced six samples with violations. A design decision needs to address the source-voltage conditions as well as local loading.

## Tests performed

| Area | Evidence |
| --- | --- |
| Backend | 44 tests passed, 55 warnings, pytest exit code 0. Temporary SQLite database and report directory. Live Gemini disabled. Ruff passed on app. |
| Frontend | 18 tests passed across eight files. TypeScript no-emit check and production build passed. The npm lint script runs TypeScript. There is no separate ESLint result. |
| Browser | Chromium via Playwright against the real React pages mounted in a temporary Vite harness. API requests went to the FastAPI test client with an isolated database and an injected test identity. A selected overload was replayed, a trial was previewed, approved in the dashboard, and its repeat opened. A diagram proposal was rejected. Restoring the first snapshot produced version 3 with the original model hash. The temporary harness was removed. |
| Reference calculation | The imported Baran and Wu 33-bus feeder agreed with the direct pandapower solution under the tolerances in [engineering methodology](ENGINEERING_METHODOLOGY.md). The separate OpenDSS test compared voltage magnitudes and passed the 0.005 pu bound. |
| Reproduction | Both [initial](examples/Challenge.json) and [repeated](examples/Recheck.json) browser downloads were replayed from the command line. All 18 samples and the associated overload trials matched. An integration test changes a saved reading and checks that replay identifies its index. |
| Reports and data | Integration tests created, downloaded and checked nonempty PDF, JSON, CSV, DOCX, XLSX, MATLAB and OpenDSS files. They checked project export, daily rows, stale status and deletion in the test database. No external licensed simulator consumed the generated scripts. |

From the backend environment run `python -m pytest -q` and `ruff check app`. From frontend run `npm run lint`, `npm test` and `npm run build`. See [offline replay](ENGINEERING_ADVERSARY.md#offline-replay) for independent sample reproduction. Use an isolated database and report directory for tests.

## Signature workflow coverage

| Steps in section 47 | Evidence and gaps |
| --- | --- |
| 1–4 | Test identity, project creation and local interpretation of 2 MW industrial requirements. Live sign-in and hosted Gemini were outside the test. |
| 5–8 | The tested network comes from structured data and templates. Sketch reconstruction and confirmation of uncertain connections are missing. |
| 9–15 | Candidate generation, catalogue selection, existing diagrams and AC, fault and loading calculations are available for the supported models. Equipment data are illustrative. |
| 16–19 | Weighted discrete selection and limited outage screening exist. Dynamic motor starts, harmonics and a validated Pareto front remain open. |
| 20–28 | The API integration exercises an undersized transformer and the separate repair engine. Browser testing exercised overload alternatives, rejection, approval, invalidation and repeated AC studies. Diagnosis is limited to measured violations and local changes. |
| 29–30 | Finite demand and voltage samples only. No probability model, continuous robustness certificate or combined outage-and-demand search. |
| 31–34 | Messages, evidence, history and export formats exist. A complete signed dossier, import round trip and independently validated third-party execution remain open. |

## Audit findings and residual risks

- Model and evidence consistency improved through stale requirement handling, model-hash guards, serialized decisions and rechecks. A regression test exercises a voltage just outside a revised boundary. Thermal checks use the lower device and project limits. The study flags unknown cable installation inputs. This test set cannot establish a general zero false-pass rate.
- The 24-hour study persists successful simulations. It uses synthetic inputs and synchronous execution. Challenge jobs commit each sample but run inside the API process. Worker recovery and load testing are pending. Full study polling transfers model snapshots and measurements, so payloads grow with network size.
- The Windows test process emitted a native exception diagnostic (0xe0465043) during the OpenDSS import path despite a successful comparison and exit code 0. Reproduce on the target host before production use. The local solver also reported unavailable optional Numba acceleration. Vite warned about chunks above 500 kB. React Router emitted future-flag notices.
- Owner scoping and authenticated report retrieval received targeted checks. This was a local functional review. Production access controls, rate limits, uploaded content handling, PostgreSQL concurrency, live identity providers and cloud deployment require separate validation. The service-account revocation and replacement described in the brief could not be verified here. The Firebase administrator must confirm both before deployment.
- An imported reference case and synthetic feeders are separately identified. Five legacy feeder identifiers remain for compatibility. Neither the planned industrial benchmark suite nor comparative performance experiments have been completed. See [research notes](LITERATURE_REVIEW.md).
- The next engineering increment should capture reviewed connectivity from drawings with explicit uncertain terminals, compare it against a hand-checked network, and require confirmation before a solver consumes it. Extend independent cases and rerun the complete signature sequence as modules become available.

All study outputs are engineering decision support. No live switching, installation authorization, certification or public deployment took place.
