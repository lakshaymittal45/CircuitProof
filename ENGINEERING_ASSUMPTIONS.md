# CircuitProof Engineering Assumptions

| Area | Current assumption | Limitation / required user confirmation |
|---|---|---|
| Load flow | Balanced positive-sequence AC model in pandapower. | Unsymmetrical, harmonic, and dynamic studies are not claimed. |
| Short circuit | Three-phase symmetrical IEC 60909-style calculations. | Single-line-to-ground and phase-to-phase studies require additional fault modeling. |
| Requirements | Missing values receive explicit default assumptions only for the compiler fallback. | Defaulted values are visible in the specification and must be confirmed by the engineer. |
| OpenDSS | Independent cross-solver validation where the native runtime is available. | Windows native crashes require subprocess isolation and remain environment-dependent. |
| Equipment catalog | Catalog ratings and prices are illustrative unless replaced by project/vendor data. | Final procurement requires vendor datasheets and project-specific standards review. |
| Phone OTP | Twilio Verify is used only when all Twilio settings are configured. | Without credentials, the API returns an explicit adapter-unconfigured response. |
| Google login | Google ID tokens are verified against configured OAuth audience. | OAuth credentials and authorized origins must be configured per deployment. |
| Reports | PDF, JSON, and CSV evidence exports are generated from solver outputs and stored model records. | DOCX/XLSX and external simulation formats are planned adapters, not claimed outputs. |
| DOCX/XLSX/MATLAB | DOCX and XLSX contain stored model/evidence fields; MATLAB `.m` exports canonical JSON inventory plus evidence metadata. | MATLAB output is an import/data adapter, not a generated time-domain or EMT simulation model. |
| OpenDSS | OpenDSS `.dss` export is generated directly from the canonical network. | Native execution remains runtime-dependent and cannot be claimed working on every Windows installation. |
| Single-line diagram symbols | SVG glyphs are a visual mapping from canonical equipment types and do not replace equipment data or solver results. | Verify symbol conventions and ratings against the applicable project standard before using diagrams as construction documents. |
