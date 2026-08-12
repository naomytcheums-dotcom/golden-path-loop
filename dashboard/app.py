"""Streamlit dashboard: load a golden-path run and see how it converged
(or didn't), attempt by attempt.

Run with:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"

st.set_page_config(page_title="golden-path-loop", page_icon="🎯", layout="wide")


def list_run_files() -> list[Path]:
    return sorted(RESULTS_DIR.glob("run_*.json"), reverse=True)


st.title("🎯 golden-path-loop")
st.caption(
    "An attempt converges only when tests pass AND every required process "
    "criterion passes — not tests alone. Each failed attempt's feedback is "
    "what fed the next one."
)

run_files = list_run_files()
if not run_files:
    st.warning(
        f"No run files found in `{RESULTS_DIR.relative_to(REPO_ROOT)}/`. Run "
        "`python -m golden_path_loop.cli --task off_by_one_pagination --agent scripted --judge scripted` first."
    )
    st.stop()

selected = st.selectbox("Run", run_files, format_func=lambda p: p.stem.removeprefix("run_"))
report = json.loads(selected.read_text(encoding="utf-8"))

col1, col2, col3 = st.columns(3)
with col1:
    st.metric("Task", report["task_id"])
with col2:
    st.metric("Converged", "yes" if report["converged"] else "no")
with col3:
    st.metric("Attempts taken", report["attempts_taken"])

st.subheader("Attempt-by-attempt")
overview = pd.DataFrame(
    [
        {
            "attempt": a["attempt_number"],
            "patch_applied": a["patch_applied"],
            "tests_passed": a["tests_passed"],
            "rubric_passed": a["trajectory_score"]["overall_passed"],
            "converged": a["tests_passed"] and a["trajectory_score"]["overall_passed"],
        }
        for a in report["attempts"]
    ]
)
st.dataframe(overview, use_container_width=True, hide_index=True)

st.subheader("Attempt detail")
attempt_number = st.selectbox("Attempt", [a["attempt_number"] for a in report["attempts"]])
attempt = next(a for a in report["attempts"] if a["attempt_number"] == attempt_number)

left, right = st.columns(2)
with left:
    st.write("**Test output**")
    st.code(attempt["test_output"] or "(none)")
with right:
    st.write("**Rubric criteria**")
    for result in attempt["trajectory_score"]["criterion_results"]:
        verdict = "PASS" if result["passed"] is True else ("FAIL" if result["passed"] is False else "INCONCLUSIVE")
        icon = {"PASS": "✅", "FAIL": "❌", "INCONCLUSIVE": "❓"}[verdict]
        required_tag = " (required)" if result["required"] else ""
        with st.expander(f"{icon} {result['criterion_id']}{required_tag} — {verdict}"):
            st.write(result["explanation"])

if attempt["feedback_given"]:
    st.subheader("Feedback fed into the next attempt")
    st.code(attempt["feedback_given"])
