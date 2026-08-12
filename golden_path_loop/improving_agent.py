"""A hardcoded, non-LLM stand-in for a coding agent — same purpose as
agent-arena's `ScriptedAgent` and rubric-judge's `ScriptedJudge`: exercise
the real pipeline with no API key and no cost. What makes this one specific
to golden-path-loop is that it's stateful across attempts: its first
attempt submits a plausible-but-wrong fix (flips the wrong operator — the
patch applies cleanly, the tests still fail), and only produces the actual
fix once its task spec contains feedback from a previous attempt. That's
what proves the loop's retry-with-feedback mechanism does something real,
rather than just retrying blindly until a hardcoded attempt number.
"""

from __future__ import annotations

import time

from agent_arena.agents.base import AgentResponse, CodingAgent, make_unified_diff
from agent_arena.task import Task

TARGET_FILE = "pkg/pagination.py"
WRONG_FIX = ("start = page * page_size", "start = page + page_size")
RIGHT_FIX = ("start = page * page_size", "start = (page - 1) * page_size")


class ScriptedImprovingAgent(CodingAgent):
    name = "scripted-improving-demo"
    model = "scripted-improving-demo"

    def solve(self, task: Task) -> AgentResponse:
        start = time.monotonic()
        has_feedback = "## Feedback from attempt" in task.spec

        before = task.read_file(TARGET_FILE)
        old, new = RIGHT_FIX if has_feedback else WRONG_FIX
        after = before.replace(old, new)
        patch = make_unified_diff(before, after, TARGET_FILE)

        explanation = (
            "Fixed the off-by-one: changed the start index to (page - 1) * page_size "
            "so pages are correctly 1-indexed."
            if has_feedback
            else "Adjusted the pagination start-index calculation."
        )

        transcript = [
            {
                "role": "assistant",
                "text": "Reviewing the pagination logic before making a change.",
                "tool_calls": [{"name": "read_file", "args": {"path": TARGET_FILE}}],
            },
            {"role": "tool", "name": "read_file", "result": before},
            {
                "role": "assistant",
                "text": explanation,
                "tool_calls": [{"name": "submit_patch", "args": {"patch": patch}}],
            },
        ]

        return AgentResponse(
            agent_name=self.name,
            task_id=task.task_id,
            patch=patch,
            turns_used=2,
            input_tokens=0,
            output_tokens=0,
            wall_time_seconds=time.monotonic() - start,
            transcript=transcript,
        )
