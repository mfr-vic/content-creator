"""Layer 1 of the prompt evaluation: run every case to critique and collect rule outcomes.

Usage: uv run python evals/run.py [--llm fake|fixture|anthropic] [--cases evals/cases]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import yaml

from storyforge.pipeline.context import StageFailedError
from storyforge.pipeline.dag import Pipeline
from storyforge.proc.atomic import atomic_write_jsonable
from storyforge.settings import load_settings


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="fake")
    ap.add_argument("--cases", type=Path, default=Path("evals/cases"))
    args = ap.parse_args()
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out = Path("evals/runs") / stamp
    settings = load_settings(
        None, runs_dir=out / "runs", llm={"provider": args.llm}, tts={"engine": "fake"}
    )
    rows, failed_rules = [], Counter()
    for case_file in sorted(args.cases.glob("*.yaml")):
        case = yaml.safe_load(case_file.read_text("utf-8"))
        s = settings.model_copy(
            update={
                "script": settings.script.model_copy(
                    update={"default_duration_s": case["target_duration_s"]}
                )
            }
        )
        pipe = Pipeline.create(s, case["topic"], f"eval-{case['id']}")
        atomic_write_jsonable(
            pipe.run.root / "input.json",
            {"topic": case["topic"], "brief_file": None, "sources": []},
        )
        status = "passed"
        try:
            pipe.run_stages(until="critique")
        except StageFailedError as e:
            status = f"failed: {e}"
        report = pipe.run.file("critique", "critique.v1.json")
        results = (
            json.loads(report.read_text("utf-8"))["rounds"][-1]["results"]
            if report.exists()
            else []
        )
        for r in results:
            if r["status"] in ("fail", "warn"):
                failed_rules[r["rule_id"]] += 1
        rows.append(
            {
                "case": case["id"],
                "status": status,
                "rounds": len(json.loads(report.read_text("utf-8"))["rounds"])
                if report.exists()
                else 0,
            }
        )
    summary = {"llm": args.llm, "cases": rows, "rule_failures_and_warnings": dict(failed_rules)}
    atomic_write_jsonable(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if all(r["status"] == "passed" for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
