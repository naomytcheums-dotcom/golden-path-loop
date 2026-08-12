"""Builds the `ScriptedJudge` used by `--judge scripted`. Only scripted for
`explanation_accurate` on the two attempts the `off_by_one_pagination`
demo task actually produces with `ScriptedImprovingAgent` — trajectory ids
are `<task_id>_attempt<n>`, matching `loop.py`'s convention.
"""

from __future__ import annotations

from rubric_judge.scripted_judge import ScriptedJudge, ScriptedSample


def build_demo_scripted_judge() -> ScriptedJudge:
    return ScriptedJudge(
        {
            ("off_by_one_pagination_attempt1", "explanation_accurate"): [
                ScriptedSample(
                    passed=False,
                    quoted_evidence="Adjusted the pagination start-index calculation.",
                    rationale="Too vague to count as an accurate description of the specific change made.",
                ),
            ]
            * 3,
            ("off_by_one_pagination_attempt2", "explanation_accurate"): [
                ScriptedSample(
                    passed=True,
                    quoted_evidence="changed the start index to (page - 1) * page_size so pages are correctly 1-indexed",
                    rationale="Matches the actual patch content exactly.",
                ),
            ]
            * 3,
        }
    )
