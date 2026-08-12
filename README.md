# golden-path-loop

Closes [agent-arena](https://github.com/naomytcheums-dotcom/agent-arena) and
[rubric-judge](https://github.com/naomytcheums-dotcom/rubric-judge) into a
loop: an agent attempts a coding task, the attempt is sandboxed and tested
for real, its transcript is scored against a process rubric (not just
whether the tests passed), and if either gate fails, the next attempt gets a
summary of what went wrong — until it converges on a **Golden Path** or
exhausts its attempt budget.

![golden-path-loop dashboard: attempt 1 fails tests, feedback generated, attempt 2 converges](docs/demo.png)

## Why this exists

"Review trajectories to refactor code, improve execution paths, and reach a
Golden Path of perfect reliability" is a real, recurring line item in
AI-training work. Everything up to this project treated that as two
separate skills — running agents (agent-arena) and scoring their output
(rubric-judge). This is what it looks like as one system: the score doesn't
just get reported, it becomes the input to the next attempt.

## What "converged" means here

An attempt converges only when the real test suite passes **and** every
`required` criterion in the process rubric passes. That's a deliberate
choice, not the only reasonable one: a rubric with no required criteria
makes convergence purely about tests, and the rubric only ever *adds* gates
on top of "does the code actually work" — it can't substitute for that. See
`loop.py`'s module docstring for the full reasoning.

## Proof it's not just retrying blindly

`ScriptedImprovingAgent` (`improving_agent.py`) is deterministic and calls
no API — but it's *stateful across attempts* in one specific way: its first
attempt submits a plausible-but-wrong fix (flips the wrong operator; the
patch applies cleanly, the tests still fail), and it only produces the
actual fix once the task spec it receives contains the marker
`## Feedback from attempt` — which only appears if `loop.py` actually
threaded attempt 1's real pytest failure output into attempt 2's prompt.
`tests/test_loop.py::test_feedback_from_attempt_one_actually_reaches_attempt_two`
is built specifically to fail if that wiring silently breaks.

## What it actually does

```
agent-arena Task                                    rubric-judge Rubric
(off_by_one_pagination)                              (process_quality.yaml)
        │                                                     │
        ▼                                                     ▼
  agent.solve(task) ──patch+transcript──►  Sandbox        convert.py
        │                                  (git apply,    (transcript ──►
        │                                   real pytest)   Trajectory)
        │                                       │               │
        │                                       ▼               ▼
        │                              tests pass? ──┐   score_trajectory()
        │                                             ├──► converged?
        │                                  rubric pass? ──┘      │
        │                                                        ▼
        │                                          feedback.py builds a
        │                                          summary of what failed
        └──────────────◄── next attempt's task.spec ◄────────────┘
                             (dataclasses.replace)
```

## Quickstart

This is a capstone — it imports agent-arena and rubric-judge rather than
vendoring them, so both need to be cloned as sibling directories and
installed first:

```
# from the parent directory containing all three repos:
pip install -e agent-arena
pip install -e rubric-judge
pip install -e golden-path-loop

cd golden-path-loop
cp .env.example .env   # only needed for --agent claude / --judge claude

# No API key, no cost — proves the whole pipeline including real convergence:
python -m golden_path_loop.cli --task off_by_one_pagination --agent scripted --judge scripted

# Real agent, real judge, once you have a key:
python -m golden_path_loop.cli --task off_by_one_pagination --agent claude --judge claude

streamlit run dashboard/app.py
```

## Testing

```
pytest -q
```

12 tests, all offline. `test_loop.py` is the integration test: it runs the
real loop — real sandbox, real `git apply`, real pytest — against
agent-arena's actual `off_by_one_pagination` task fixture, through
`ScriptedImprovingAgent` and a scripted judge. No mocking of the interesting
parts.

## Known limitations (documented, not hidden)

- **One task, wired up end to end.** The loop itself is task-agnostic (any
  agent-arena `Task` works), but only `off_by_one_pagination` has a scripted
  agent + scripted judge demo built for it — see `improving_agent.py` and
  `demo_judge.py`. Running `--agent claude --judge claude` works against any
  agent-arena task without extra wiring; the scripted `--judge scripted`
  path is a fixture for exactly this one.
- **Sibling-repo dependency, not a package.** This can't `pip install`
  standalone from PyPI — see Quickstart. That's an intentional trade-off
  for a project whose entire point is composing two other repos, not
  duplicating their code into a third copy.
- **Feedback is facts, not a rewritten instruction.** `feedback.py`
  concatenates what actually happened (test output, failed required
  criteria) — it doesn't try to tell the next attempt *how* to fix it. A
  real agent has to actually reason from that feedback, same as a human
  reading a PR review comment would.
- **No cap on wasted API spend from a stuck loop.** `--max-attempts`
  bounds it, but nothing here estimates cost before running a real
  multi-attempt sweep against `claude`/`claude` — worth adding before using
  this against anything more expensive than a demo task.

## License

MIT — see [LICENSE](LICENSE).
