"""Run small AC sweeps off the request thread. Persist progress after each sample."""

import logging
import time
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.engineering.adversary import validate_inputs, sample_with_trials
from app.models.db_models import NetworkModelVersion, SimulationRun


def source(db, run):
    config = run.solver_config_json
    version = db.get(NetworkModelVersion, run.model_version_id)
    return validate_inputs(config, version.canonical_json)


def run_sweep(bind, run_id):
    start = time.perf_counter()
    with Session(bind, expire_on_commit=False) as db:
        try:
            run = db.get(SimulationRun, run_id)
            if not run:
                return
            config = run.solver_config_json
            net, spec = source(db, run)
            result = run.result
            db.commit()
            cases = []
            for index, point in enumerate(config["points"]):
                case = sample_with_trials(net, spec, **point)
                case["reference"] = f"{run_id}/{index}"
                case["calculated_at"] = datetime.now(timezone.utc).isoformat()
                cases.append(case)
                result.detailed_results_json = {"cases": cases.copy()}
                result.summary_json = {
                    key: sum(r["outcome"] == key for r in cases)
                    for key in ("VIOLATION", "INCONCLUSIVE", "NO_VIOLATION_OBSERVED")
                }
                run.execution_time_ms = (time.perf_counter() - start) * 1000
                if len(cases) == len(config["points"]):
                    run.converged = all(r["measurements"]["converged"] for r in cases)
                    run.status = "completed"
                db.commit()
        except Exception:
            db.rollback()
            logging.exception("AC sweep %s interrupted", run_id)
            db.query(SimulationRun).filter_by(id=run_id).update(
                {
                    "status": "failed",
                    "error_message": "Calculation interrupted. Review completed samples and retry.",
                }
            )
            db.commit()
