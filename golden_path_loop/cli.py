"""Command-line entrypoint:

    python -m golden_path_loop.cli --task off_by_one_pagination --agent scripted --judge scripted

Runs the golden-path loop for one task, prints each attempt's outcome, and
writes a timestamped JSON report the dashboard can load.

Tasks are loaded from agent-arena's `tasks/` directory — located via
`agent_arena.__file__`, not a hardcoded path, so this works regardless of
where agent-arena is cloned, as long as it's `pip install -e`'d (see
README). This project intentionally doesn't vendor agent-arena's task
fixtures; it imports them.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import agent_arena

from golden_path_loop.loop import run_golden_path
from rubric_judge.judge import Judge
from rubric_judge.rubric import load_rubric

REPO_ROOT = Path(__file__).resolve().parent.parent
RUBRICS_DIR = REPO_ROOT / "rubrics"
RESULTS_DIR = REPO_ROOT / "results"
AGENT_ARENA_TASKS_DIR = Path(agent_arena.__file__).resolve().parent.parent / "tasks"


def build_agent(name: str):
    if name == "scripted":
        from golden_path_loop.improving_agent import ScriptedImprovingAgent

        return ScriptedImprovingAgent()
    if name == "claude":
        from agent_arena.agents.claude_agent import ClaudeAgent

        return ClaudeAgent()
    raise ValueError(f"unknown agent '{name}' (expected 'claude' or 'scripted')")


def build_judge(name: str) -> Judge | None:
    if name == "none":
        return None
    if name == "scripted":
        from golden_path_loop.demo_judge import build_demo_scripted_judge

        return build_demo_scripted_judge()
    if name == "claude":
        from rubric_judge.judge import ClaudeJudge

        return ClaudeJudge()
    raise ValueError(f"unknown judge '{name}' (expected 'claude', 'scripted', or 'none')")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, help="agent-arena task id, e.g. off_by_one_pagination")
    parser.add_argument("--rubric", default=str(RUBRICS_DIR / "process_quality.yaml"))
    parser.add_argument("--agent", default="claude", choices=["claude", "scripted"])
    parser.add_argument("--judge", default="claude", choices=["claude", "scripted", "none"])
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--n-samples", type=int, default=3)
    args = parser.parse_args(argv)

    from agent_arena.task import load_task

    task = load_task(AGENT_ARENA_TASKS_DIR, args.task)
    rubric = load_rubric(Path(args.rubric))
    agent = build_agent(args.agent)
    judge = build_judge(args.judge)

    print(f"Running golden-path loop: task='{task.task_id}' agent='{agent.name}' rubric='{rubric.rubric_id}'")
    report = run_golden_path(
        task, agent, rubric, judge=judge, max_attempts=args.max_attempts, n_samples=args.n_samples
    )

    print()
    for attempt in report.attempts:
        status = "PASS" if (attempt.tests_passed and attempt.trajectory_score.overall_passed) else "FAIL"
        print(
            f"Attempt {attempt.attempt_number}: tests={'pass' if attempt.tests_passed else 'fail'} "
            f"rubric={'pass' if attempt.trajectory_score.overall_passed else 'fail'} -> {status}"
        )
        if attempt.feedback_given:
            print(f"  feedback for next attempt:\n  {attempt.feedback_given.replace(chr(10), chr(10) + '  ')}")

    print(f"\nConverged: {report.converged} after {report.attempts_taken} attempt(s)")

    if not report.converged:
        print("Did not converge within the attempt budget.", file=sys.stderr)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = RESULTS_DIR / f"run_{timestamp}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    import json

    out_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0 if report.converged else 1


if __name__ == "__main__":
    raise SystemExit(main())
