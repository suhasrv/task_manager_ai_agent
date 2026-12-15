"""Unit tests for Phase B Langfuse tracing & NumPy latency/cost metrics."""

import csv
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from langchain_core.messages import AIMessage

from backend.agents.task_agent import TaskManagerAgent
from backend.evals.compute_phase_b_metrics import compute_csv_metrics
from backend.observability import langfuse_client


def test_langfuse_disabled_by_default_returns_empty_config():
    """Tracing stays disabled unless opted in to protect Langfuse monthly quota."""
    settings = SimpleNamespace(
        LANGFUSE_TRACING_ENABLED=False,
        LANGFUSE_PUBLIC_KEY="pk-test",
        LANGFUSE_SECRET_KEY="sk-test",
        LANGFUSE_BASE_URL="https://cloud.langfuse.com",
    )
    cfg = langfuse_client.build_langfuse_invoke_config(
        settings=settings,
        prompt_version="v2.0.0",
        model_provider="nvidia",
        model_id="nvidia/nemotron-3.5-super-vl-120b-a12b",
        tier="nvidia_super_vl",
    )
    assert cfg == {}


def test_langfuse_missing_keys_degrades_gracefully(monkeypatch):
    """Missing keys degrade cleanly without raising exceptions."""
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    settings = SimpleNamespace(
        LANGFUSE_TRACING_ENABLED=True,
        LANGFUSE_PUBLIC_KEY="",
        LANGFUSE_SECRET_KEY="",
        LANGFUSE_BASE_URL="https://cloud.langfuse.com",
    )
    assert langfuse_client.is_langfuse_enabled(settings) is False
    assert (
        langfuse_client.build_langfuse_invoke_config(
            settings=settings,
            prompt_version="v2.0.0",
            model_provider="nvidia",
            model_id="nvidia/nemotron-3.5-super-vl-120b-a12b",
            tier="nvidia_super_vl",
        )
        == {}
    )


def test_langfuse_config_tags_prompt_version_and_model_provider(monkeypatch):
    """Enabled tracing creates CallbackHandler and attaches prompt_version + model_provider tags."""
    fake_client = MagicMock()
    monkeypatch.setattr(langfuse_client, "_ensure_langfuse_client", lambda settings: fake_client)

    class FakeHandler:
        def __init__(self, public_key=None):
            self.public_key = public_key

    import langfuse.langchain

    monkeypatch.setattr(langfuse.langchain, "CallbackHandler", FakeHandler)

    settings = SimpleNamespace(
        LANGFUSE_TRACING_ENABLED=True,
        LANGFUSE_PUBLIC_KEY="pk-test-123",
        LANGFUSE_SECRET_KEY="sk-test-456",
        LANGFUSE_BASE_URL="https://cloud.langfuse.com",
    )
    cfg = langfuse_client.build_langfuse_invoke_config(
        settings=settings,
        prompt_version="v2.0.0",
        model_provider="nvidia",
        model_id="nvidia/nemotron-3.5-super-vl-120b-a12b",
        tier="nvidia_super_vl",
        extra_tags=["eval", "suite:dev"],
        extra_metadata={"case_id": "create_01"},
    )

    assert len(cfg["callbacks"]) == 1
    assert isinstance(cfg["callbacks"][0], FakeHandler)
    assert "prompt_version:v2.0.0" in cfg["tags"]
    assert "model_provider:nvidia" in cfg["tags"]
    assert "eval" in cfg["tags"]
    assert cfg["metadata"]["prompt_version"] == "v2.0.0"
    assert cfg["metadata"]["model_provider"] == "nvidia"
    assert cfg["metadata"]["langfuse_tags"] == cfg["tags"]
    assert cfg["metadata"]["case_id"] == "create_01"


@pytest.mark.asyncio
async def test_agent_process_user_input_passes_langfuse_config_when_enabled(monkeypatch):
    """TaskManagerAgent forwards Langfuse config with tags into graph.invoke when enabled."""
    agent = TaskManagerAgent()
    captured = {}

    def sync_graph_with_config(state, config=None):
        captured["config"] = config
        return {
            "messages": state["messages"] + [AIMessage(content="Task scheduled.")],
            "tools_called": ["create_task"],
            "tool_results": [],
        }

    mock_graph = MagicMock()
    mock_graph.invoke.side_effect = sync_graph_with_config
    monkeypatch.setattr(agent, "_get_graph_for_provider", lambda provider: mock_graph)
    monkeypatch.setattr(agent, "_get_provider_order", lambda: ["nvidia_super_vl"])

    sentinel_handler = object()
    monkeypatch.setattr(
        "backend.agents.task_agent.build_langfuse_invoke_config",
        lambda **kwargs: {
            "callbacks": [sentinel_handler],
            "tags": [f"prompt_version:{kwargs['prompt_version']}", f"model_provider:{kwargs['model_provider']}"],
            "metadata": {"prompt_version": kwargs["prompt_version"], "model_provider": kwargs["model_provider"]},
        },
    )

    res = await agent.process_user_input("Create task for standup", tracing_enabled=True)
    assert res["status"] == "success"
    assert captured["config"]["callbacks"] == [sentinel_handler]
    assert "prompt_version:v2.0.0" in captured["config"]["tags"]
    assert "model_provider:nvidia" in captured["config"]["tags"]


def test_compute_phase_b_metrics_numpy_p50_p95_and_free_tier(tmp_path: Path):
    """NumPy p50/p95 latency, avg tokens, and free-tier vs priced cost match exact formulas."""
    csv_file = tmp_path / "sample_evals.csv"
    rows = [
        {"id": "1", "pass": "True", "latency_ms": "100.0", "input_tokens": "1000", "output_tokens": "200"},
        {"id": "2", "pass": "True", "latency_ms": "200.0", "input_tokens": "2000", "output_tokens": "400"},
        {"id": "3", "pass": "False", "latency_ms": "300.0", "input_tokens": "3000", "output_tokens": "600"},
        {"id": "4", "pass": "True", "latency_ms": "1000.0", "input_tokens": "4000", "output_tokens": "800"},
    ]
    with csv_file.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    free_stats = compute_csv_metrics(csv_file)
    exp_p50, exp_p95 = np.percentile([100.0, 200.0, 300.0, 1000.0], [50, 95])
    assert free_stats["p50_ms"] == round(float(exp_p50), 2)
    assert free_stats["p95_ms"] == round(float(exp_p95), 2)
    assert free_stats["avg_input_tokens"] == 2500.0
    assert free_stats["avg_output_tokens"] == 500.0
    assert free_stats["avg_total_tokens"] == 3000.0
    assert "free tier" in free_stats["cost_per_request"]

    paid_stats = compute_csv_metrics(csv_file, input_price_per_1m=1.0, output_price_per_1m=2.0)
    # avg_in=2500 ($0.0025), avg_out=500 ($0.0010) -> $0.0035 / req
    assert paid_stats["avg_cost_usd"] == pytest.approx(0.0035, abs=1e-6)
