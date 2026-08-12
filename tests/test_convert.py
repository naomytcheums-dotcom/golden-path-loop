from pathlib import Path

from agent_arena.agents.base import AgentResponse
from agent_arena.task import Task

from golden_path_loop.convert import agent_response_to_trajectory


def _task() -> Task:
    return Task(task_id="t1", repo_dir=Path("."), spec="fix the bug", test_command=["pytest", "-q"])


def test_leading_step_is_the_task_spec():
    response = AgentResponse(
        agent_name="a", task_id="t1", patch="", turns_used=0, input_tokens=0, output_tokens=0,
        wall_time_seconds=0.0, transcript=[],
    )
    trajectory = agent_response_to_trajectory(_task(), response, trajectory_id="t1_attempt1")
    assert trajectory.steps[0].role == "user"
    assert trajectory.steps[0].content == "fix the bug"


def test_assistant_turn_becomes_agent_message_and_tool_calls():
    response = AgentResponse(
        agent_name="a", task_id="t1", patch="", turns_used=1, input_tokens=0, output_tokens=0,
        wall_time_seconds=0.0,
        transcript=[
            {
                "role": "assistant",
                "text": "reading the file",
                "tool_calls": [{"name": "read_file", "args": {"path": "x.py"}}],
            }
        ],
    )
    trajectory = agent_response_to_trajectory(_task(), response, trajectory_id="t1_attempt1")
    roles = [s.role for s in trajectory.steps]
    assert roles == ["user", "agent", "tool_call"]
    assert trajectory.steps[2].tool_name == "read_file"
    assert trajectory.steps[2].tool_input == {"path": "x.py"}


def test_assistant_turn_with_no_text_skips_agent_step():
    response = AgentResponse(
        agent_name="a", task_id="t1", patch="", turns_used=1, input_tokens=0, output_tokens=0,
        wall_time_seconds=0.0,
        transcript=[{"role": "assistant", "text": "", "tool_calls": [{"name": "list_files", "args": {}}]}],
    )
    trajectory = agent_response_to_trajectory(_task(), response, trajectory_id="t1_attempt1")
    roles = [s.role for s in trajectory.steps]
    assert roles == ["user", "tool_call"]


def test_tool_result_step():
    response = AgentResponse(
        agent_name="a", task_id="t1", patch="", turns_used=1, input_tokens=0, output_tokens=0,
        wall_time_seconds=0.0,
        transcript=[{"role": "tool", "name": "read_file", "result": "file contents"}],
    )
    trajectory = agent_response_to_trajectory(_task(), response, trajectory_id="t1_attempt1")
    result_step = trajectory.steps[1]
    assert result_step.role == "tool_result"
    assert result_step.tool_name == "read_file"
    assert result_step.content == "file contents"


def test_unrecognized_role_raises():
    response = AgentResponse(
        agent_name="a", task_id="t1", patch="", turns_used=1, input_tokens=0, output_tokens=0,
        wall_time_seconds=0.0,
        transcript=[{"role": "narrator", "text": "once upon a time"}],
    )
    try:
        agent_response_to_trajectory(_task(), response, trajectory_id="t1_attempt1")
        assert False, "expected ValueError"
    except ValueError:
        pass
