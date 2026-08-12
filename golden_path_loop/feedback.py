"""Turns a failed attempt into the text handed to the next one: what the
patch actually did (applied or not), what the tests actually said, and
which required process criteria the trajectory failed. Deliberately just
concatenated facts, not a rewritten "here's what you should do instead" —
the point is to give the next attempt the same information a human
reviewer would leave in a PR comment, not to solve the task for it.
"""

from __future__ import annotations

from agent_arena.sandbox import PatchResult, TestRunResult
from rubric_judge.scorer import TrajectoryScore


def build_feedback(
    patch_result: PatchResult, test_result: TestRunResult | None, trajectory_score: TrajectoryScore
) -> str:
    lines: list[str] = []

    if not patch_result.applied:
        lines.append(f"Your patch did not apply: {patch_result.stderr.strip()}")
    elif test_result is not None and not test_result.passed:
        lines.append(f"The patch applied, but tests failed:\n{test_result.stdout.strip()}")

    for result in trajectory_score.criterion_results:
        if result.required and result.passed is not True:
            lines.append(f"Process requirement failed ('{result.criterion_id}'): {result.explanation}")

    return "\n\n".join(lines)
