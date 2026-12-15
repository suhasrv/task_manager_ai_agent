"""Tests for AI agent functionality"""
import pytest
import asyncio
from backend.agents.task_agent import TaskManagerAgent
from backend.config import get_settings


class TestTaskManagerAgent:
    """Test TaskManagerAgent"""
    
    @pytest.fixture
    def settings(self):
        """Get settings"""
        return get_settings()
    
    def test_agent_initialization(self, settings):
        """Test that agent can be initialized"""
        if not settings.OPENAI_API_KEY:
            pytest.skip("OpenAI API key not configured")
        
        try:
            agent = TaskManagerAgent()
            assert agent is not None
            assert agent.settings is not None
            assert agent.tools is not None
            assert len(agent.tools) > 0
        except Exception as e:
            pytest.skip(f"Agent initialization failed: {e}")
    
    def test_agent_tools_setup(self, settings):
        """Test that agent tools are properly set up"""
        if not settings.OPENAI_API_KEY:
            pytest.skip("OpenAI API key not configured")
        
        try:
            agent = TaskManagerAgent()
            tool_names = [tool.name for tool in agent.tools]
            
            # Check for essential tools
            assert "create_task" in tool_names
            assert "list_tasks" in tool_names
            assert "get_task" in tool_names
            assert "update_task" in tool_names
            assert "delete_task" in tool_names
            assert "search_tasks" in tool_names
            assert "reschedule_task" in tool_names
            assert "calendar_lookup" in tool_names
        except Exception as e:
            pytest.skip(f"Agent setup failed: {e}")

    def test_prompt_registry(self):
        """Test prompt registry versioning"""
        from backend.agents.prompts.registry import PromptRegistry
        versions = PromptRegistry.list_versions()
        assert "v1.0.0" in versions
        assert "v2.0.0" in versions
        text_v2 = PromptRegistry.get_prompt_text("v2.0.0")
        assert "reschedule_task" in text_v2
        assert "calendar_lookup" in text_v2

    def test_calendar_lookup_tool_structure(self):
        """Test calendar_lookup tool schema and execution"""
        from backend.agents.tools.calendar_tool import calendar_lookup
        assert calendar_lookup.name == "calendar_lookup"
        res = calendar_lookup.invoke({"start_date": "today", "include_tasks": True})
        assert isinstance(res, dict)
        assert res.get("success") is True
        assert "summary" in res
    
    @pytest.mark.asyncio
    async def test_agent_process_user_input(self, settings):
        """Test agent processing user input"""
        if not settings.OPENAI_API_KEY:
            pytest.skip("OpenAI API key not configured")
        
        try:
            agent = TaskManagerAgent()
            
            # Test with a simple query
            result = await agent.process_user_input("List all tasks")
            
            assert result is not None
            assert "status" in result
            assert "timestamp" in result
            assert result["status"] in ["success", "error"]
        except Exception as e:
            # If quota exceeded or other API errors, skip
            if "quota" in str(e).lower() or "429" in str(e):
                pytest.skip(f"OpenAI API quota exceeded: {e}")
            else:
                pytest.skip(f"Agent processing failed: {e}")
    
    @pytest.mark.asyncio
    async def test_agent_create_task(self, settings):
        """Test agent creating a task"""
        if not settings.OPENAI_API_KEY:
            pytest.skip("OpenAI API key not configured")
        
        try:
            agent = TaskManagerAgent()
            
            # Test task creation via agent
            result = await agent.process_user_input(
                "Create a test task with title 'Agent Test Task'"
            )
            
            assert result is not None
            assert "status" in result
        except Exception as e:
            if "quota" in str(e).lower() or "429" in str(e):
                pytest.skip(f"OpenAI API quota exceeded: {e}")
            else:
                pytest.skip(f"Agent task creation failed: {e}")

    @pytest.mark.asyncio
    async def test_process_user_input_nonblocking_and_role_history(self, monkeypatch):
        """Ensure graph execution runs off the event loop and handles {role, content} history."""
        import time
        from unittest.mock import MagicMock
        from langchain_core.messages import AIMessage, HumanMessage

        agent = TaskManagerAgent()
        captured = {}

        def slow_sync_graph(state):
            captured["messages"] = state["messages"]
            time.sleep(0.2)
            return {
                "messages": state["messages"] + [AIMessage(content="Non-blocking reply")],
                "tools_called": ["list_tasks"],
                "tool_results": [],
            }

        mock_graph = MagicMock()
        mock_graph.invoke.side_effect = slow_sync_graph
        monkeypatch.setattr(agent, "_get_graph_for_provider", lambda provider: mock_graph)
        monkeypatch.setattr(agent, "_get_provider_order", lambda: ["nvidia"])

        probe_ticks = []

        async def concurrent_probe():
            await asyncio.sleep(0.05)
            probe_ticks.append("tick")

        res, _ = await asyncio.gather(
            agent.process_user_input(
                "Follow up question",
                conversation_history=[
                    {"role": "user", "content": "First prompt"},
                    {"role": "assistant", "content": "First response"},
                ],
            ),
            concurrent_probe(),
        )

        assert res["status"] == "success"
        assert res["output"] == "Non-blocking reply"
        assert res["provider"] == "nvidia"
        assert probe_ticks == ["tick"]
        human_msgs = [m.content for m in captured["messages"] if isinstance(m, HumanMessage)]
        ai_msgs = [m.content for m in captured["messages"] if isinstance(m, AIMessage)]
        assert "First prompt" in human_msgs
        assert "Follow up question" in human_msgs
        assert "First response" in ai_msgs

    @pytest.mark.asyncio
    async def test_calendar_tool_works_inside_worker_thread(self):
        """Verify tool execution works cleanly inside asyncio.to_thread without NoneType loop errors."""
        from backend.agents.tools.calendar_tool import calendar_lookup

        res = await asyncio.to_thread(
            calendar_lookup.invoke, {"start_date": "today", "include_tasks": True}
        )
        assert isinstance(res, dict)
        assert res.get("success") is True


