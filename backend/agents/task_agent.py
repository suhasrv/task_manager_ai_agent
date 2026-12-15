import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from loguru import logger

from backend.agents.graph import create_task_manager_graph
from backend.agents.prompts.registry import PromptRegistry
from backend.agents.tools.calendar_tool import calendar_lookup
from backend.agents.tools.reminder_tool import create_reminder, list_reminders
from backend.agents.tools.reschedule_tool import reschedule_task
from backend.agents.tools.task_crud_tool import (
    create_task,
    delete_task,
    get_task,
    list_tasks,
    search_tasks,
    update_task,
)
from backend.config import get_settings
from backend.observability import build_langfuse_invoke_config, invoke_traced_graph

# Fix for httpx 0.28.0+ compatibility with OpenAI client used for NVIDIA NIM
try:
    import httpx

    _orig_client_init = httpx.Client.__init__
    _orig_async_init = httpx.AsyncClient.__init__

    def _patched_client_init(self, *args, **kwargs):
        if "proxies" in kwargs:
            p = kwargs.pop("proxies")
            if p and "proxy" not in kwargs:
                kwargs["proxy"] = p
        return _orig_client_init(self, *args, **kwargs)

    def _patched_async_init(self, *args, **kwargs):
        if "proxies" in kwargs:
            p = kwargs.pop("proxies")
            if p and "proxy" not in kwargs:
                kwargs["proxy"] = p
        return _orig_async_init(self, *args, **kwargs)

    httpx.Client.__init__ = _patched_client_init
    httpx.AsyncClient.__init__ = _patched_async_init

    from openai._base_client import AsyncHttpxClientWrapper, SyncHttpxClientWrapper

    orig_sync = SyncHttpxClientWrapper.__init__

    def patched_sync(self, *args, **kwargs):
        kwargs.pop("proxies", None)
        return orig_sync(self, *args, **kwargs)

    SyncHttpxClientWrapper.__init__ = patched_sync

    orig_async = AsyncHttpxClientWrapper.__init__

    def patched_async(self, *args, **kwargs):
        kwargs.pop("proxies", None)
        return orig_async(self, *args, **kwargs)

    AsyncHttpxClientWrapper.__init__ = patched_async

    logger.info("Applied httpx compatibility patch for NVIDIA NIM OpenAI-compatible client")
except Exception as e:
    logger.warning(f"Could not apply httpx compatibility patch: {e}")


NVIDIA_MODEL_TIERS: List[Dict[str, Any]] = [
    {
        "tier": "nvidia_super_vl",
        "display_name": "NVIDIA Nemotron 3.5 Super VL 120B",
        "model_attr": "NVIDIA_SUPER_VL_MODEL",
        "default_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "key_attr": "NVIDIA_SUPER_VL_API_KEY",
        "timeout": 60.0,
        "seed": 42,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": True}},
    },
    {
        "tier": "nvidia_lightning",
        "display_name": "NVIDIA Nemotron 3.5 Lightning 30B",
        "model_attr": "NVIDIA_LIGHTNING_MODEL",
        "default_model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "key_attr": "NVIDIA_LIGHTNING_API_KEY",
        "timeout": 60.0,
        "seed": None,
        "extra_body": {
            "chat_template_kwargs": {"enable_thinking": True},
            "reasoning_budget": 16384,
        },
    },
    {
        "tier": "nvidia_ultra",
        "display_name": "NVIDIA Nemotron 3 Ultra 550B",
        "model_attr": "NVIDIA_ULTRA_MODEL",
        "default_model": "nvidia/nemotron-3-ultra-550b-a55b",
        "key_attr": "NVIDIA_ULTRA_API_KEY",
        "timeout": 90.0,
        "seed": None,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": True}},
    },
]

_TIER_BY_KEY: Dict[str, Dict[str, Any]] = {spec["tier"]: spec for spec in NVIDIA_MODEL_TIERS}


class TaskManagerAgent:
    """
    AI Task Manager Agent orchestrated via LangGraph StateGraph
    with 3-tier NVIDIA Nemotron NIM failover, structured Pydantic tools, and prompt versioning.
    """

    def __init__(self, prompt_version: str = "v2.0.0"):
        self.settings = get_settings()
        self.prompt_version = prompt_version
        self.tools = self._setup_tools()
        self.graphs: Dict[str, Any] = {}
        self.llm_instances: Dict[str, BaseChatModel] = {}

        # Initialize primary NVIDIA NIM LLM
        self.llm = self._initialize_llm_with_fallback()
        logger.info(f"TaskManagerAgent initialized with LangGraph (prompt: {self.prompt_version})")

    def _setup_tools(self) -> List[Any]:
        """Configure all structured tools available to the LangGraph agent."""
        return [
            create_task,
            get_task,
            list_tasks,
            update_task,
            delete_task,
            search_tasks,
            reschedule_task,
            calendar_lookup,
            create_reminder,
            list_reminders,
        ]

    def _resolve_tier_config(self, tier_key: str) -> Optional[Dict[str, Any]]:
        """Resolve model ID, API key, and inference options for an NVIDIA model tier."""
        spec = _TIER_BY_KEY.get(tier_key)
        if not spec and tier_key == "nvidia":
            spec = NVIDIA_MODEL_TIERS[0]
        if not spec:
            return None

        api_key = (
            getattr(self.settings, spec["key_attr"], "") or ""
        ).strip() or (getattr(self.settings, "NVIDIA_API_KEY", "") or "").strip()
        if not api_key:
            return None

        model_id = (
            getattr(self.settings, spec["model_attr"], "") or spec["default_model"]
        ).strip()
        return {
            **spec,
            "api_key": api_key,
            "model_id": model_id,
        }

    def _get_provider_order(self) -> List[str]:
        """Determine NVIDIA NIM model try-order, putting active NVIDIA_MODEL first."""
        configured_primary = (getattr(self.settings, "NVIDIA_MODEL", "") or "").strip()
        available = [
            spec["tier"]
            for spec in NVIDIA_MODEL_TIERS
            if self._resolve_tier_config(spec["tier"]) is not None
        ]
        if not configured_primary:
            return available

        preferred_tier = None
        for tier in available:
            cfg = self._resolve_tier_config(tier)
            if cfg and cfg["model_id"] == configured_primary:
                preferred_tier = tier
                break

        if preferred_tier:
            return [preferred_tier] + [t for t in available if t != preferred_tier]
        return available

    def _create_llm_for_provider(self, provider: str) -> Optional[BaseChatModel]:
        """Instantiate an NVIDIA NIM ChatOpenAI client for a given Nemotron model tier."""
        try:
            cfg = self._resolve_tier_config(provider)
            if not cfg:
                return None

            base_url = getattr(
                self.settings, "NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"
            )
            logger.info(f"Connecting to NVIDIA API at {base_url} with model {cfg['model_id']}")
            kwargs: Dict[str, Any] = {
                "base_url": base_url,
                "api_key": cfg["api_key"],
                "model": cfg["model_id"],
                "temperature": self.settings.LLM_TEMPERATURE,
                "top_p": 0.95,
                "max_tokens": 16384,
                "extra_body": cfg["extra_body"],
                "request_timeout": cfg["timeout"],
                "max_retries": 1,
            }
            if cfg.get("seed") is not None:
                kwargs["seed"] = cfg["seed"]
            return ChatOpenAI(**kwargs)
        except Exception as e:
            logger.warning(f"Failed to create NVIDIA LLM for tier '{provider}': {e}")
        return None

    def _get_graph_for_provider(self, provider: str):
        """Get or create cached LangGraph workflow for an NVIDIA model tier."""
        if provider in self.graphs:
            return self.graphs[provider]

        llm = self._create_llm_for_provider(provider)
        if not llm:
            return None

        self.llm_instances[provider] = llm
        graph = create_task_manager_graph(
            llm=llm,
            tools=self.tools,
            prompt_version=self.prompt_version,
        )
        self.graphs[provider] = graph
        return graph

    def _initialize_llm_with_fallback(self) -> BaseChatModel:
        """Initialize primary NVIDIA NIM LLM from available Nemotron tiers."""
        for tier in self._get_provider_order():
            llm = self._create_llm_for_provider(tier)
            if llm:
                cfg = self._resolve_tier_config(tier)
                model_label = cfg["model_id"] if cfg else tier
                logger.info(f"✅ Initialized primary NVIDIA LLM: {model_label}")
                return llm

        raise RuntimeError(
            "Failed to initialize any NVIDIA NIM LLM. Please configure NVIDIA_API_KEY in .env"
        )

    async def process_user_input(
        self,
        user_input: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        prompt_version: Optional[str] = None,
        tracing_enabled: Optional[bool] = None,
        trace_tags: Optional[List[str]] = None,
        trace_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Process user input through the LangGraph StateGraph with NVIDIA tier failover."""
        active_version = prompt_version or self.prompt_version
        logger.info(f"LangGraph processing input: '{user_input}' (prompt: {active_version})")

        system_text = PromptRegistry.get_prompt_text(active_version).format(
            current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        messages = [SystemMessage(content=system_text)]

        if conversation_history:
            for item in conversation_history[-6:]:
                role = (item.get("role") or "").lower()
                content = item.get("content")
                if role == "user" and content:
                    messages.append(HumanMessage(content=str(content)))
                elif role == "assistant" and content:
                    messages.append(AIMessage(content=str(content)))
                else:
                    u_text = item.get("user")
                    a_text = item.get("assistant")
                    if u_text:
                        messages.append(HumanMessage(content=str(u_text)))
                    if a_text:
                        messages.append(AIMessage(content=str(a_text)))

        enhanced_input = user_input
        u_lower = user_input.lower().strip()
        if u_lower in ["yes", "y"]:
            if conversation_history:
                for msg in reversed(conversation_history[-3:]):
                    assist = (msg.get("assistant") or msg.get("content") or "").lower()
                    if "created successfully" in assist and "id:" in assist:
                        import re

                        raw_txt = msg.get("assistant") or msg.get("content") or ""
                        match = re.search(
                            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
                            raw_txt,
                            re.I,
                        )
                        if match:
                            enhanced_input = f"Create a reminder for task {match.group(0)} in 1 hour"
                            break
            if enhanced_input == user_input:
                enhanced_input = (
                    f"{user_input} - show me the details of the tasks from the previous search results"
                )

        messages.append(HumanMessage(content=enhanced_input))

        provider_order = self._get_provider_order()
        if not provider_order:
            return {
                "status": "error",
                "error": "No NVIDIA API keys configured",
                "output": "⚠️ **No NVIDIA API Keys Configured**. Please check `.env` configuration.",
                "timestamp": datetime.now().isoformat(),
            }

        provider_errors: Dict[str, str] = {}

        for tier in provider_order:
            try:
                graph = self._get_graph_for_provider(tier)
                if not graph:
                    provider_errors[tier] = "Initialization returned None"
                    continue

                cfg = self._resolve_tier_config(tier)
                active_model_id = (
                    cfg["model_id"]
                    if cfg
                    else (getattr(self.settings, "NVIDIA_MODEL", None) or self.settings.LLM_MODEL)
                )
                logger.info(f"Executing LangGraph with NVIDIA tier '{tier}' ({active_model_id})")
                initial_state = {
                    "messages": messages,
                    "current_provider": active_model_id,
                    "retry_count": 0,
                    "tools_called": [],
                    "tool_results": [],
                    "errors": [],
                    "prompt_version": active_version,
                    "intermediate_steps": [],
                }

                invoke_config = build_langfuse_invoke_config(
                    settings=self.settings,
                    prompt_version=active_version,
                    model_provider="nvidia",
                    model_id=active_model_id,
                    tier=tier,
                    force_enable=tracing_enabled,
                    extra_tags=trace_tags,
                    extra_metadata=trace_metadata,
                )

                # Run graph off the asyncio event loop so concurrent API routes never stall
                state_result = await asyncio.to_thread(
                    invoke_traced_graph,
                    graph,
                    initial_state,
                    invoke_config or None,
                    prompt_version=active_version,
                )

                final_messages = state_result.get("messages", [])
                output = ""
                if final_messages:
                    last_msg = final_messages[-1]
                    if isinstance(last_msg, AIMessage):
                        output = last_msg.content or ""

                tools_called = state_result.get("tools_called", [])
                tool_results = state_result.get("tool_results", [])
                if not output and tool_results:
                    last_res = tool_results[-1].get("result")
                    if isinstance(last_res, dict):
                        output = (
                            last_res.get("message")
                            or last_res.get("summary")
                            or str(last_res)
                        )
                    elif isinstance(last_res, list):
                        output = f"Found {len(last_res)} item(s)."
                    else:
                        output = str(last_res)

                if not output:
                    output = "I have processed your request successfully."

                logger.info(
                    f"✅ LangGraph response generated by '{active_model_id}'. Tools called: {tools_called}"
                )
                return {
                    "status": "success",
                    "output": output,
                    "provider": "nvidia",
                    "model": active_model_id,
                    "tier": tier,
                    "tools_used": tools_called,
                    "prompt_version": active_version,
                    "timestamp": datetime.now().isoformat(),
                }

            except Exception as e:
                err_msg = str(e)
                logger.warning(
                    f"⚠️ NVIDIA tier '{tier}' encountered error: {err_msg}. Switching to next NVIDIA model..."
                )
                provider_errors[tier] = err_msg

        logger.error(f"All configured NVIDIA tiers {provider_order} failed: {provider_errors}")
        lines = []
        for tier, err in provider_errors.items():
            spec = _TIER_BY_KEY.get(tier)
            name = spec["display_name"] if spec else tier
            lines.append(f"- **{name}**: ❌ {str(err)[:100]}")

        return {
            "status": "error",
            "error": "All NVIDIA NIM endpoints quota exceeded or unavailable",
            "output": (
                "⚠️ **All NVIDIA NIM API Tiers Unavailable**\n\n"
                + "\n".join(lines)
                + "\n\n💡 **Tip**: You can still create and manage tasks manually anytime using the **'Create Task'** page!"
            ),
            "provider_errors": provider_errors,
            "timestamp": datetime.now().isoformat(),
        }

    async def get_task_summary(self) -> Dict[str, Any]:
        """Get high-level summary of all tasks."""
        summary_prompt = (
            "Analyze all tasks and provide a total count by status and priority, overdue tasks, "
            "and workload recommendations."
        )
        return await self.process_user_input(summary_prompt)

    async def suggest_next_task(self) -> Dict[str, Any]:
        """AI recommendation for next task to work on."""
        prompt = "Based on priorities, due dates, and workload, what task should I work on next?"
        return await self.process_user_input(prompt)
