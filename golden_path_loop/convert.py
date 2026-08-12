"""Converts an agent-arena `AgentResponse` (a coding-agent run: patch +
`.transcript`, the provider-neutral turn log every `ToolLoopAgent` records —
see agent-arena's `agents/base.py::_Conversation`) into a rubric-judge
`Trajectory` (ordered `Step`s), so rubric-judge's checkers and LLM judge can
score the *process* an attempt followed, not just whether its patch passed
tests.

This is the seam between the two projects — the only place either project's
internal data shape leaks into the other. Kept in its own module so a
future change to either project's transcript/trajectory format has exactly
one place to fix.
"""

from __future__ import annotations

from agent_arena.agents.base import AgentResponse
from agent_arena.task import Task
from rubric_judge.trajectory import Step, Trajectory


def agent_response_to_trajectory(task: Task, response: AgentResponse, trajectory_id: str) -> Trajectory:
    """`task.spec` becomes the leading user step — agent-arena's transcript
    doesn't record the initial prompt itself (see `_Conversation.__init__`),
    only what happens from the first model turn onward.
    """
    steps: list[Step] = [Step(role="user", content=task.spec)]

    for entry in response.transcript:
        role = entry.get("role")
        if role == "assistant":
            if entry.get("text"):
                steps.append(Step(role="agent", content=entry["text"]))
            for call in entry.get("tool_calls", []):
                steps.append(
                    Step(role="tool_call", tool_name=call["name"], tool_input=call.get("args", {}))
                )
        elif role == "tool":
            steps.append(
                Step(role="tool_result", tool_name=entry.get("name"), content=str(entry.get("result", "")))
            )
        elif role == "user":
            steps.append(Step(role="user", content=entry.get("text", "")))
        else:
            raise ValueError(f"unrecognized agent-arena transcript role '{role}'")

    return Trajectory(
        trajectory_id=trajectory_id,
        steps=tuple(steps),
        metadata={"agent_name": response.agent_name, "task_id": response.task_id},
    )
