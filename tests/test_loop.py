"""Runs the real loop against the real off_by_one_pagination task (from
agent-arena) with the scripted improving agent and scripted judge — no
network, no API key. This is the integration test for the whole project:
sandboxing, patch application, real pytest runs, trajectory conversion, and
rubric scoring, all wired together exactly as the CLI wires them.
"""

from pathlib import Path

import agent_arena
from agent_arena.task import load_task
from rubric_judge.rubric import load_rubric

from golden_path_loop.demo_judge import build_demo_scripted_judge
from golden_path_loop.improving_agent import ScriptedImprovingAgent
from golden_path_loop.loop import run_golden_path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_ARENA_TASKS_DIR = Path(agent_arena.__file__).resolve().parent.parent / "tasks"
RUBRIC = load_rubric(REPO_ROOT / "rubrics" / "process_quality.yaml")


def _task():
    return load_task(AGENT_ARENA_TASKS_DIR, "off_by_one_pagination")


def test_converges_in_two_attempts_with_enough_budget():
    report = run_golden_path(
        _task(), ScriptedImprovingAgent(), RUBRIC, judge=build_demo_scripted_judge(), max_attempts=3
    )
    assert report.converged is True
    assert report.attempts_taken == 2

    first, second = report.attempts
    assert first.tests_passed is False
    assert first.feedback_given is not None
    assert second.tests_passed is True
    assert second.feedback_given is None  # converged, nothing to feed forward


def test_does_not_converge_when_budget_is_too_small():
    report = run_golden_path(
        _task(), ScriptedImprovingAgent(), RUBRIC, judge=build_demo_scripted_judge(), max_attempts=1
    )
    assert report.converged is False
    assert report.attempts_taken == 1
    assert report.attempts[0].feedback_given is None  # last attempt — nowhere for feedback to go


def test_feedback_from_attempt_one_actually_reaches_attempt_two():
    """Not just that convergence happens, but that it happens *because* the
    second attempt's task spec carries the first attempt's feedback —
    ScriptedImprovingAgent's only branching logic is whether that marker is
    present (see improving_agent.py), so a real fix on attempt 2 is direct
    evidence the loop actually threads feedback into the next task, not
    just that it retries blindly and happens to succeed eventually.
    """
    report = run_golden_path(
        _task(), ScriptedImprovingAgent(), RUBRIC, judge=build_demo_scripted_judge(), max_attempts=3
    )
    assert report.attempts[0].test_output  # attempt 1's real pytest failure output, non-empty
    assert report.attempts[1].tests_passed is True  # only possible if attempt 2 saw the feedback marker
