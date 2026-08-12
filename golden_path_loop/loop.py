"""The convergence loop: attempt the task, sandbox the patch and run the
real tests (ground truth — did it actually work), score the attempt's
transcript against a process rubric (did it get there the right way), and
if either gate fails, hand the next attempt a summary of what went wrong.
Stops on the first attempt that clears both gates, or when the attempt
budget runs out.

What "converged" means here, stated explicitly: tests passing AND every
`required` rubric criterion passing. A rubric with no required criteria
(or none at all) makes convergence purely about tests — the rubric adds
gates, it doesn't replace the ground truth of "does the code work."
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from agent_arena.agents.base import AgentError, CodingAgent
from agent_arena.sandbox import Sandbox, TestRunResult
from agent_arena.task import Task
from rubric_judge.judge import Judge
from rubric_judge.rubric import Rubric
from rubric_judge.scorer import TrajectoryScore, score_trajectory

from golden_path_loop.convert import agent_response_to_trajectory
from golden_path_loop.feedback import build_feedback


@dataclass(frozen=True)
class AttemptResult:
    attempt_number: int
    patch_applied: bool
    tests_passed: bool
    test_output: str
    trajectory_score: TrajectoryScore
    feedback_given: str | None  # what was fed into the *next* attempt, if there was one

    def to_dict(self) -> dict:
        return {
            "attempt_number": self.attempt_number,
            "patch_applied": self.patch_applied,
            "tests_passed": self.tests_passed,
            "test_output": self.test_output,
            "trajectory_score": self.trajectory_score.to_dict(),
            "feedback_given": self.feedback_given,
        }


@dataclass(frozen=True)
class ConvergenceReport:
    task_id: str
    agent_name: str
    rubric_id: str
    attempts: tuple[AttemptResult, ...]
    converged: bool
    attempts_taken: int

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "agent_name": self.agent_name,
            "rubric_id": self.rubric_id,
            "attempts": [a.to_dict() for a in self.attempts],
            "converged": self.converged,
            "attempts_taken": self.attempts_taken,
        }


def run_golden_path(
    task: Task,
    agent: CodingAgent,
    rubric: Rubric,
    judge: Judge | None = None,
    max_attempts: int = 3,
    n_samples: int = 3,
) -> ConvergenceReport:
    attempts: list[AttemptResult] = []
    current_task = task

    for attempt_number in range(1, max_attempts + 1):
        try:
            response = agent.solve(current_task)
        except AgentError as exc:
            # The agent itself gave up (e.g. hit its own turn budget without
            # submitting a patch) — record it as a failed, un-retryable attempt
            # rather than crashing the whole sweep.
            trajectory = agent_response_to_trajectory(
                current_task,
                _empty_response(agent, current_task),
                trajectory_id=f"{task.task_id}_attempt{attempt_number}",
            )
            score = score_trajectory(rubric, trajectory, judge=judge, n_samples=n_samples)
            attempts.append(
                AttemptResult(
                    attempt_number=attempt_number,
                    patch_applied=False,
                    tests_passed=False,
                    test_output=str(exc),
                    trajectory_score=score,
                    feedback_given=None,
                )
            )
            break

        with Sandbox(task) as sandbox:  # always the pristine original repo, never current_task's
            patch_result = sandbox.apply_patch(response.patch)
            test_result: TestRunResult | None = sandbox.run_tests() if patch_result.applied else None

        trajectory = agent_response_to_trajectory(
            current_task, response, trajectory_id=f"{task.task_id}_attempt{attempt_number}"
        )
        score = score_trajectory(rubric, trajectory, judge=judge, n_samples=n_samples)

        tests_passed = bool(test_result and test_result.passed)
        converged_this_attempt = tests_passed and score.overall_passed
        is_last_attempt = attempt_number == max_attempts

        feedback = None
        if not converged_this_attempt and not is_last_attempt:
            feedback = build_feedback(patch_result, test_result, score)

        attempts.append(
            AttemptResult(
                attempt_number=attempt_number,
                patch_applied=patch_result.applied,
                tests_passed=tests_passed,
                test_output=(test_result.stdout if test_result else patch_result.stderr),
                trajectory_score=score,
                feedback_given=feedback,
            )
        )

        if converged_this_attempt:
            break

        if feedback:
            current_task = dataclasses.replace(
                current_task,
                spec=(
                    f"{task.spec}\n\n"
                    f"## Feedback from attempt {attempt_number}\n{feedback}\n\n"
                    "Try again, taking this feedback into account."
                ),
            )

    return ConvergenceReport(
        task_id=task.task_id,
        agent_name=agent.name,
        rubric_id=rubric.rubric_id,
        attempts=tuple(attempts),
        converged=attempts[-1].tests_passed and attempts[-1].trajectory_score.overall_passed,
        attempts_taken=len(attempts),
    )


def _empty_response(agent: CodingAgent, task: Task):
    from agent_arena.agents.base import AgentResponse

    return AgentResponse(
        agent_name=agent.name,
        task_id=task.task_id,
        patch="",
        turns_used=0,
        input_tokens=0,
        output_tokens=0,
        wall_time_seconds=0.0,
        transcript=[],
    )
