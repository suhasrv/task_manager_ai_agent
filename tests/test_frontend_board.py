"""Tests for Task Management Board single-line action layout and UI state flows."""
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from frontend.api.client import APIClient


def _sample_tasks():
    return [
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "title": "Fix auth token refresh",
            "description": "Pending bug",
            "priority": "urgent",
            "status": "pending",
            "due_date": "2026-12-20",
            "estimated_hours": 2.0,
            "tags": ["auth", "security"],
        },
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "title": "Build LangGraph evals",
            "description": "In progress work",
            "priority": "high",
            "status": "in_progress",
            "due_date": "2026-12-18",
            "estimated_hours": 3.5,
            "tags": ["ai"],
        },
        {
            "id": "33333333-3333-3333-3333-333333333333",
            "title": "Update README docs",
            "description": "Completed item",
            "priority": "medium",
            "status": "completed",
            "due_date": "2026-12-15",
            "estimated_hours": 1.0,
            "tags": ["docs"],
        },
    ]


def test_task_board_actions_and_batch_states():
    """Verify Kanban, Compact List, batch controls, and delete confirm controls render."""
    with patch.object(APIClient, "check_health", return_value=True), patch.object(
        APIClient, "list_tasks", return_value=_sample_tasks()
    ):
        at = AppTest.from_file("frontend/app.py", default_timeout=15).run()
        at.sidebar.button(key="nav_task_board").click().run()
        assert not at.exception

        labels = [b.label for b in at.main.button]
        for expected in ("Start", "Complete", "Reopen", "Copy ID", "Delete", "Delete All Tasks (3)"):
            assert expected in labels

        # Enable Multi-Select Mode and confirm compact batch controls appear
        at.toggle(key="tb_select_mode").set_value(True).run()
        assert not at.exception
        batch_labels = [b.label for b in at.main.button]
        for expected in ("All", "Clear", "Delete (0)", "Delete All"):
            assert expected in batch_labels

        # Open card delete confirmation row
        at.button(key="btn_del_22222222-2222-2222-2222-222222222222").click().run()
        assert not at.exception
        confirm_labels = [b.label for b in at.main.button]
        assert "Confirm Delete" in confirm_labels
        assert "Cancel" in confirm_labels

        # Switch to Compact List mode
        at.radio[0].set_value(":material/view_list: Compact List").run()
        assert not at.exception


def test_theme_css_enforces_single_line_action_bars():
    """Verify theme.css enforces nowrap, single-line bars, and NVIDIA glass tokens."""
    css_path = Path("frontend/assets/theme.css")
    css = css_path.read_text(encoding="utf-8")

    assert '[data-testid="stMainBlockContainer"]' in css
    assert '[class*="st-key-card_actions_"]' in css
    assert '[class*="_batch_btns"]' in css
    assert "white-space: nowrap !important;" in css
    assert "flex-wrap: nowrap !important;" in css
    assert '[data-testid="stIconMaterial"]' in css
    for token in (
        "#000000",
        "#1A1A1A",
        "#262626",
        "#76B900",
        "#8DD017",
        "#FFFFFF",
        "#AAAAAA",
        "#5E5C63",
        "rgba(26, 26, 26, 0.65)",
        "rgba(118, 185, 0, 0.12)",
        "rgba(0, 0, 0, 0.75)",
    ):
        assert token in css
