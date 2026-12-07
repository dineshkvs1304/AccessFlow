import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path

from app.evaluation.agent_eval import load_cases, read_results, regressions, run_cases, summarize


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("data/golden/agent_cases.json"))
    parser.add_argument("--output", type=Path, default=Path("reports/agent-eval"))
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--model", help="Optional live Groq model; uses API quota")
    args = parser.parse_args()
    results = asyncio.run(run_cases(load_cases(args.dataset), args.model))
    summary = summarize(results)
    if args.baseline:
        baseline_payload = json.loads(args.baseline.read_text(encoding="utf-8"))
        if (
            baseline_payload["dataset_sha256"]
            != hashlib.sha256(args.dataset.read_bytes()).hexdigest()
        ):
            raise ValueError("Baseline dataset differs.")
        if baseline_payload["mode"] != ("hybrid-live" if args.model else "offline"):
            raise ValueError("Baseline evaluation mode differs.")
    changes = regressions(read_results(args.baseline), results) if args.baseline else []
    args.output.mkdir(parents=True, exist_ok=True)
    payload = {
        "mode": "hybrid-live" if args.model else "offline",
        "model": args.model,
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "summary": summary,
        "regressions": changes,
        "results": [r.model_dump(mode="json") for r in results],
    }
    (args.output / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    with (args.output / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "case_id",
                "expected",
                "actual",
                "passed",
                "duration_ms",
                "evidence_recall",
                "failed_checks",
            ]
        )
        for r in results:
            writer.writerow(
                [
                    r.case_id,
                    r.expected,
                    r.actual,
                    r.passed,
                    r.duration_ms,
                    r.evidence_recall,
                    ";".join(k for k, v in r.checks.items() if not v),
                ]
            )
    lines = [
        "# Agent evaluation",
        "",
        f"Mode: {payload['mode']}",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    lines.extend(f"| {k} | {v} |" for k, v in summary.items())
    lines.extend(
        [
            "",
            "## Failed cases",
            *[f"- {r.case_id}: {r.actual}" for r in results if not r.passed],
            "",
            "## Regressions",
            *[f"- {key}" for key in changes],
        ]
    )
    (args.output / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Reports: {args.output}")
    return int(not all(r.passed for r in results) or bool(changes))


if __name__ == "__main__":
    raise SystemExit(main())
