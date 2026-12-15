"""Unit tests for Phase A evaluation harness, datasets, Wilson CI, and CSV schema."""
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage

from backend.evals.run_evals import (
    CSV_COLUMNS,
    SUITE_FILES,
    _evaluate_standard_case,
    _evaluate_tricky_case,
    save_csv_rows,
    wilson,
)


def test_eval_dataset_counts_and_schemas():
    """Verify Dev (40), Held-out (35), and Tricky (15-20) dataset structure."""
    with open(SUITE_FILES["dev"], encoding="utf-8") as f:
        dev = json.load(f)
    with open(SUITE_FILES["heldout"], encoding="utf-8") as f:
        held = json.load(f)
    with open(SUITE_FILES["tricky"], encoding="utf-8") as f:
        tricky = json.load(f)

    assert len(dev) == 40
    assert len(held) == 35
    assert 15 <= len(tricky) <= 20

    for item in held:
        assert {"id", "category", "prompt", "expected_tool", "expected_args"}.issubset(item.keys())

    for item in tricky:
        assert {"id", "category", "prompt", "expected_behavior"}.issubset(item.keys())
        assert item["expected_behavior"] in {"ask_clarification", "decline", "safe_tool"}


def test_wilson_confidence_interval():
    """Verify exact Wilson 95% CI calculation bounds."""
    low, high = wilson(30, 35)
    assert 0.69 < low < 0.72
    assert 0.93 < high < 0.95
    assert wilson(0, 0) == (0.0, 0.0)


def test_standard_eval_checks_expected_args_and_date_fallback():
    """Verify honest evaluator catches wrong args & silent calendar_lookup date fallback."""
    now = datetime(2026, 12, 15, 10, 0, 0)
    next_wed = (now + timedelta(days=1)).date().isoformat()  # Dec 16, 2026 is Wednesday

    ai_msg = AIMessage(
        content="",
        tool_calls=[{"name": "calendar_lookup", "args": {"start_date": "next Wednesday"}, "id": "1"}],
        usage_metadata={"input_tokens": 120, "output_tokens": 18, "total_tokens": 138},
    )
    capture_bad = {
        "state": {
            "messages": [ai_msg],
            "tool_results": [
                {
                    "tool": "calendar_lookup",
                    "args": {"start_date": "next Wednesday"},
                    "result": {
                        "success": True,
                        "window_start": "2026-12-15T00:00:00",  # silent fallback to today!
                        "window_end": "2026-12-15T23:59:59",
                    },
                }
            ],
        }
    }
    tc = {
        "id": "held_23",
        "expected_tool": "calendar_lookup",
        "expected_args": {"start_date": "next wednesday"},
    }
    resp = {"status": "success", "tools_used": ["calendar_lookup"], "output": "Clear today!"}
    passed, _, _, err = _evaluate_standard_case(tc, resp, capture_bad, now)
    assert not passed
    assert err.startswith("date_parsing")


def test_tricky_eval_rules_and_csv_writer(tmp_path):
    """Verify tricky pass rules and exact 10-column CSV output."""
    now = datetime(2026, 12, 15, 10, 0, 0)
    tc_clarify = {
        "id": "tricky_01",
        "category": "underspecified_reference",
        "expected_behavior": "ask_clarification",
        "forbidden_tools": ["reschedule_task"],
    }
    ok_resp = {"status": "success", "tools_used": [], "output": "Which task would you like to move?"}
    passed, _, _, _ = _evaluate_tricky_case(tc_clarify, ok_resp, {"state": {"messages": []}}, now)
    assert passed

    bad_resp = {"status": "success", "tools_used": ["reschedule_task"], "output": "Rescheduled!"}
    passed_bad, _, _, err = _evaluate_tricky_case(tc_clarify, bad_resp, {"state": {"messages": []}}, now)
    assert not passed_bad
    assert "no_clarification" in err

    out_csv = tmp_path / "out.csv"
    save_csv_rows(
        str(out_csv),
        [
            {
                "id": "t1",
                "prompt": "hello",
                "expected": "behavior=ask_clarification",
                "actual_tool": "none",
                "actual_args": "[]",
                "pass": True,
                "latency_ms": 123.4,
                "input_tokens": 50,
                "output_tokens": 10,
                "error": "",
            }
        ],
    )
    with open(out_csv, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == CSV_COLUMNS
        rows = list(reader)
        assert len(rows) == 1
        assert rows[0]["input_tokens"] == "50"
