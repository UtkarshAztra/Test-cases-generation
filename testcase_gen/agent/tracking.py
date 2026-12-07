"""Optional MLflow logging of generation / eval runs (trace.mlflow: true).

The JSONL trace stays the mandatory record; this mirrors summary params/metrics/artifacts into
the repo's MLflow experiment. All text passes through redact() before it is logged.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from testcase_gen.agent.trace import redact


def enabled(cfg) -> bool:
    return bool(cfg.trace.get("mlflow", False))


def log_run(cfg, name: str, params: dict, metrics: dict, artifacts: list[Path] | None = None,
            tracking_uri: str | None = None, experiment: str | None = None) -> str | None:
    """Log one MLflow run; returns the run id (None when disabled)."""
    if not enabled(cfg) and tracking_uri is None:
        return None
    import mlflow
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    if experiment:
        mlflow.set_experiment(experiment)
    with mlflow.start_run(run_name=name) as run:
        mlflow.log_params({k: redact(str(v))[:500] for k, v in params.items()})
        mlflow.log_metrics({k: float(v) for k, v in metrics.items() if v is not None})
        with tempfile.TemporaryDirectory() as td:
            for a in artifacts or []:
                a = Path(a)
                if a.exists() and a.is_file():
                    safe = Path(td) / a.name
                    safe.write_text(redact(a.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
                    mlflow.log_artifact(str(safe))
        return run.info.run_id


def log_story_result(cfg, result, artifacts: list[Path] | None = None) -> str | None:
    covered = {a for c in result.cases for a in c["covers"]} & set(result.acs)
    params = {"story": result.key, "model": result.model, "knowledge_hash": result.knowledge_hash,
              "config_hash": result.config_hash, **{f"prompt_{k}": v for k, v in result.prompt_hashes.items()}}
    metrics = {"cases": len(result.cases), "steps": sum(len(c["steps"]) for c in result.cases),
               "ac_coverage": len(covered) / (len(result.acs) or 1), "review_rounds": len(result.review_rounds),
               "rule_issues_final": len(result.issues), "open_flags": len(result.open_flags),
               **{f"rule_issues_round{r['round']}": len(r["rule_issues"]) for r in result.review_rounds}}
    return log_run(cfg, f"generate-{result.key}", params, metrics, artifacts)
