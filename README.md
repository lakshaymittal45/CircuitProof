# CircuitProof

CircuitProof is a web-based workstation for designing and analyzing three-phase electrical distribution networks. It brings requirements, network models, candidate architectures, engineering calculations, optimization, verification evidence, and reports together in project-based workflows.

> **Engineering notice:** CircuitProof is a decision-support and computational verification tool, not a substitute for review by a qualified electrical engineer. Results depend on the supplied data, assumptions, equipment models, and calculation methods. Its verification records are not statutory, regulatory, or commissioning certification.

Repository: [github.com/lakshaymittal45/CircuitProof](https://github.com/lakshaymittal45/CircuitProof)

## Review a design

In **Requirements**, set the transformer rating, vector group and impedance, PV module wattage, wind capacity and storage type. Save the structured form. Choose designs in **Architecture candidates** before generating. The additional templates include a normally open split bus, three parallel transformers, wind generation and a grid-connected hybrid microgrid.

For a day study, select a candidate and open **Single-line & 3D → 3D → Run day** or use the Scenarios page. Click a chart, drag the hour slider or start playback. Select equipment to review its traces. Each graph can be saved as SVG. See the [hybrid study and CSV](documentation/examples/Hybrid-study.md) for sample inputs and limitations.

Generate and select an architecture, then open **Single-line & 3D**. Compare the schematic and block drawing side by side, select an equipment ID to inspect ratings, or orbit the 3D model. Use **Fit width** for wide networks. Download each complete drawing as SVG and the equipment schedule as CSV.

The [industrial example](documentation/examples/README.md) includes both drawings, a 3D preview, the equipment schedule and the basis for the displayed calculations.

## Challenge and revise a design

Open **Engineering Adversary** after selecting an architecture. Sweep demand and grid voltage, open a failed cell, replay it and compare changes. Approving a preview creates a new version, runs nominal ProofCheck and repeats the original sweep. For a direct edit, use the project conversation or the drawing inspector. All prices in the worked example are illustrative.

The [2 MW walkthrough](documentation/ENGINEERING_ADVERSARY.md) includes two downloadable studies and offline replay commands. In the example, an extra parallel cable run brought feeder loading below the configured limit at 120% demand and nominal grid voltage. Six of nine operating points still had violations.

See the [implementation matrix](documentation/IMPLEMENTATION_MATRIX.md), [API and storage reference](documentation/API_DOCUMENTATION.md), [research notes](documentation/LITERATURE_REVIEW.md) and [technical report](documentation/TECHNICAL_REPORT.md) for scope and test evidence.

## What it does

- Organizes work into persistent projects with requirements, messages, network versions, and audit history.
- Accepts structured electrical requirements and can interpret natural-language input. Google Gemini is optional; deterministic engineering calculations do not depend on it.
- Represents networks as a versioned canonical model, validates topology and equipment data, and generates candidate arrangements such as radial, dual-transformer, main-tie-main, and grid-plus-renewables designs.
- Runs engineering analyses including AC load flow, short circuit, voltage, cable, transformer, protection-coordination, contingency, and operating-scenario calculations.
- Optimizes candidate designs, records ProofCheck verification evidence, tracks dependencies for invalidation, and proposes repairs for engineer review.
- Presents projects and results in a React interface with linked single-line, block and 3D network views, charts, and downloadable project/report exports.
- Supports Firebase-based authentication. Provider credentials and settings must be configured for the chosen login flows.

The project is under active development. Some integrations and workflows remain incomplete or depend on external services and runtimes; see [PROJECT_STATUS.md](PROJECT_STATUS.md) and [documentation/DEVELOPMENT_ROADMAP.md](documentation/DEVELOPMENT_ROADMAP.md).

## How it works

The backend follows an engineering-first pipeline:

1. **Capture requirements.** Users enter a structured specification or provide natural-language input. The optional Gemini integration can help interpret requirements; validation and explicit assumptions are handled separately.
2. **Build and validate a network.** Requirements inform a canonical electrical network model. The backend checks topology and equipment compatibility and versions model changes.
3. **Generate and analyze designs.** Deterministic architecture templates create candidate networks. Engineering solvers calculate operating and fault behavior; optimization can rank feasible alternatives.
4. **Verify and record evidence.** ProofCheck evaluates supported rules and constraints and records results with model hashes and calculation details. A dependency graph helps identify results that need to be rerun after model changes.
5. **Review and report.** Repair proposals are evaluated against the model and remain subject to engineer review. Results can be explored in the frontend and exported in supported formats.

AI may assist with interpretation or summaries, but it does not replace the calculation engines or turn an unchecked design into a verified one.

## Technology

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, ELK, Three.js, Plotly.js, and Firebase Web SDK.
- **Backend:** Python 3.11+, FastAPI, Pydantic, SQLAlchemy, and Alembic.
- **Engineering:** pandapower, OpenDSS adapter, Pyomo/HiGHS, Z3, NetworkX, NumPy, SciPy, and pandas.
- **Storage:** SQLite is available for local development and tests; PostgreSQL is used by the Docker Compose setup.

## Run locally

### Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm
- Git
- Optional: Docker Desktop for the containerized setup

### 1. Configure the backend

From the repository root, create a local environment file:

```powershell
Copy-Item .env.example .env
```

Review `.env` and set a unique `SECRET_KEY`. SQLite is the default for local development. Gemini and Firebase Admin settings are optional for the backend, but authentication and provider-dependent features require valid configuration.

Create a Python virtual environment and install the backend with development dependencies:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The API health check is at `http://127.0.0.1:8000/health`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

### 2. Configure and run the frontend

In another terminal:

```powershell
Copy-Item frontend\.env.example frontend\.env.local
Set-Location frontend
npm ci
npm run dev
```

Vite runs at `http://localhost:5173` and proxies `/api` requests to the local backend. To use Firebase sign-in, fill in the `VITE_FIREBASE_*` web-app settings in `frontend/.env.local`, configure the relevant sign-in provider in Firebase Console, and set the backend Firebase Admin credentials in the root `.env`. Keep service-account JSON files outside the repository. Never place Firebase Admin or Gemini secrets in `VITE_*` variables.

On Windows, after creating the backend environment and installing frontend dependencies, `.\start-circuitproof.bat` can launch both development servers in separate terminals.

## Run with Docker Compose

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open `http://localhost:5173`. The frontend container serves the built application and proxies API and health requests to FastAPI; PostgreSQL stores backend data. Configure any Firebase web values needed at frontend build time in the root `.env`.

The included Compose configuration is for local development/demo use. It contains example database and application credentials, and does not provide production secret management, a production database policy, or a complete production deployment. Replace these settings and review CORS, authentication, persistence, and network exposure before deploying.

## Configuration

| Variable | Purpose |
| --- | --- |
| `APP_ENV`, `APP_DEBUG` | Backend environment and debug mode. Production mode requires debug to be disabled. |
| `SECRET_KEY` | Backend secret; use a unique value of at least 32 characters in production. |
| `DATABASE_URL` | SQLAlchemy database URL. Defaults to local SQLite; Compose configures PostgreSQL. |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins permitted by backend CORS. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional backend-only Gemini integration settings. |
| `FIREBASE_PROJECT_ID`, `FIREBASE_SERVICE_ACCOUNT_PATH` | Firebase Admin configuration for backend token verification. |
| `VITE_FIREBASE_*` | Firebase Web SDK configuration for the frontend; set in `frontend/.env.local` or the frontend build environment. |
| `VITE_API_BASE_URL` | Frontend API base URL. Leave unset for local Vite proxying; set to the deployed API base ending in `/api` for a hosted frontend. |

See [.env.example](.env.example) and [frontend/.env.example](frontend/.env.example) for the available settings. Do not commit `.env` files, service-account credentials, or API secrets.

## Project layout

```text
backend/
  app/
    api/                 FastAPI routes
    core/                Settings and authentication
    database/            Database session and initialization
    engineering/         Network model, solvers, optimization, verification, reports
    services/             Application services
    tests/                Backend tests
  alembic/                Database migrations
frontend/
  src/
    auth/                 Authentication state and provider integration
    components/           Shared UI and charts
    features/             Project, requirements, architecture, and analysis screens
    services/             Backend API client
documentation/            Architecture, engineering methodology, roadmap, and research notes
docker-compose.yml        Local multi-container setup
```

Further design details are in [SYSTEM_ARCHITECTURE.md](documentation/SYSTEM_ARCHITECTURE.md) and [ENGINEERING_METHODOLOGY.md](documentation/ENGINEERING_METHODOLOGY.md).

## Tests and checks

Backend tests:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend tests, type check, and production build:

```powershell
Set-Location frontend
npm test
npm run lint
npm run build
```

## Deployment notes

The frontend is a Vite single-page application and can be built with `npm run build` from `frontend/`. Firebase Hosting configuration is in `frontend/firebase.json`; set `VITE_API_BASE_URL` to the public FastAPI base URL ending in `/api` before a hosted build. The FastAPI backend must be deployed separately with production database, Firebase Admin credentials as needed, and CORS configured for the deployed frontend origin.

Do not deploy the example Docker Compose credentials or development settings to production.
