from agent_arena.sandbox import PatchResult, TestRunResult
from rubric_judge.scorer import CriterionResult, TrajectoryScore

from golden_path_loop.feedback import build_feedback


def _score(criterion_results: list[CriterionResult]) -> TrajectoryScore:
    return TrajectoryScore(
        trajectory_id="t1", rubric_id="r1", criterion_results=tuple(criterion_results),
        weighted_score=1.0, overall_passed=True, needs_human_review=False,
    )


def test_feedback_mentions_patch_failure_first():
    patch_result = PatchResult(applied=False, stderr="context mismatch")
    feedback = build_feedback(patch_result, None, _score([]))
    assert "did not apply" in feedback
    assert "context mismatch" in feedback


def test_feedback_mentions_test_failures_when_patch_applied():
    patch_result = PatchResult(applied=True, stderr="")
    test_result = TestRunResult(passed=False, returncode=1, stdout="1 failed, 3 passed", stderr="")
    feedback = build_feedback(patch_result, test_result, _score([]))
    assert "tests failed" in feedback
    assert "1 failed, 3 passed" in feedback


def test_feedback_omits_test_section_when_tests_pass():
    patch_result = PatchResult(applied=True, stderr="")
    test_result = TestRunResult(passed=True, returncode=0, stdout="4 passed", stderr="")
    feedback = build_feedback(patch_result, test_result, _score([]))
    assert "tests failed" not in feedback


def test_feedback_lists_failed_required_criteria():
    patch_result = PatchResult(applied=True, stderr="")
    test_result = TestRunResult(passed=True, returncode=0, stdout="4 passed", stderr="")
    failed_required = CriterionResult(
        criterion_id="read_before_submit", kind="objective", passed=False, weight=1.0,
        required=True, explanation="never called read_file",
    )
    passing_optional = CriterionResult(
        criterion_id="bounded_turns", kind="objective", passed=False, weight=0.5,
        required=False, explanation="too many turns",
    )
    feedback = build_feedback(patch_result, test_result, _score([failed_required, passing_optional]))
    assert "read_before_submit" in feedback
    assert "bounded_turns" not in feedback  # not required, shouldn't clutter the feedback
