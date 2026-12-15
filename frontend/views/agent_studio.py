import streamlit as st
from frontend.components.badges import tool_badge
from frontend.components.icons import render_page_header, icon_squircle, svg_icon, render_html


def render_agent_studio_view(api_client) -> None:
    """
    Render AI Agent Studio with live model telemetry, prompt versioning,
    interactive categorized prompt library, and conversational agent interaction.
    """
    render_page_header(
        title="AI Agent Studio",
        subtitle="Autonomous LangGraph StateGraph agent powered by NVIDIA Nemotron 3.5 / 3.0 NIM, ChromaDB vector memory, and structured tools.",
        icon_name="smart_toy",
        variant="indigo",
        eyebrow="Agentic Orchestrator",
    )

    prompt_meta = api_client.get_prompt_version()
    active_version = prompt_meta.get("active_version", "v2.0.0")
    model_name = prompt_meta.get("model", "nvidia/nemotron-3.5-super-vl-120b-a12b")
    quota_info = api_client.get_chat_quota() if hasattr(api_client, "get_chat_quota") else {"limit": 20, "remaining": 20}
    quota_rem = quota_info.get("remaining", 20)
    quota_limit = quota_info.get("limit", 20)

    bolt_icon = svg_icon("bolt", size=13, color="#8DD017")
    tag_icon = svg_icon("label", size=13, color="#AAAAAA")
    target_icon = svg_icon("target", size=13, color="#8DD017")

    # Studio Header Telemetry Banner
    render_html(
        f"""
        <div class="glass-panel" style="margin-bottom: 1.25rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.75rem;">
            <div style="display: flex; align-items: center; gap: 0.85rem;">
                {icon_squircle("neurology", variant="green", size=22)}
                <div>
                    <div style="font-weight: 700; color: #FFFFFF; font-size: 0.98rem;">
                        NVIDIA NIM 3-Tier Nemotron &middot; LangGraph
                    </div>
                    <div style="font-size: 0.8rem; color: #AAAAAA;">
                        Structured tool calling: <code style="color: #8DD017;">calendar_lookup</code>, <code style="color: #8DD017;">reschedule_task</code>, <code style="color: #8DD017;">create_task</code>, <code style="color: #8DD017;">search_tasks</code>
                    </div>
                </div>
            </div>
            <div style="display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap;">
                <span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12);">
                    {bolt_icon}<span>{model_name}</span>
                </span>
                <span class="mono-id" style="color: #AAAAAA; border-color: rgba(255, 255, 255, 0.12);">
                    {tag_icon}<span>Prompt: {active_version}</span>
                </span>
                <span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12);">
                    {target_icon}<span>Quota: {quota_rem}/{quota_limit}/hr</span>
                </span>
            </div>
        </div>
        """
    )

    prompt_to_send = None

    # Quick Action Prompt Pills
    st.markdown(
        "<p style='font-size: 0.84rem; color: #AAAAAA; font-weight: 600; margin-bottom: 0.4rem;'>Quick Action Triggers:</p>",
        unsafe_allow_html=True,
    )
    p1, p2, p3, p4 = st.columns(4)

    with p1:
        if st.button("Today's Schedule", icon=":material/calendar_month:", use_container_width=True):
            prompt_to_send = "What tasks are scheduled for today?"
    with p2:
        if st.button("Suggest Next Task", icon=":material/track_changes:", use_container_width=True):
            prompt_to_send = "What is the single most important task I should tackle next and why?"
    with p3:
        if st.button("Show Urgent Tasks", icon=":material/warning:", use_container_width=True):
            prompt_to_send = "Show me all urgent and overdue tasks that need my attention."
    with p4:
        if st.button("Workload Summary", icon=":material/analytics:", use_container_width=True):
            prompt_to_send = "Give me an executive summary of my total workload and priorities."

    # Interactive Categorized Prompt Library
    prompt_categories = [
        (
            ":material/calendar_month: Schedule & Deadlines",
            "Tool: <code>calendar_lookup</code> &middot; Multi-source deadline aggregation",
            "cal",
            [
                "What tasks and meetings are scheduled for today?",
                "Show me all deadlines coming up this week.",
                "Do I have any tasks due tomorrow?",
                "What tasks are currently overdue and requiring immediate action?",
            ],
        ),
        (
            ":material/add_task: Create Tasks",
            "Tool: <code>create_task</code> &middot; Pydantic schema validation & ChromaDB vectorization",
            "create",
            [
                "Create an urgent task 'Fix security vulnerability in authentication' due tomorrow with 3 hours estimate tagged #security #auth",
                "Add a task 'Draft Q4 engineering roadmap' with high priority due this Friday estimated at 4 hours",
                "Create a medium task 'Update dependencies and run pytest suite' due next Monday",
                "Add a task 'Prepare presentation slides for stakeholder review' estimated at 2 hours tagged #presentation",
            ],
        ),
        (
            ":material/event_repeat: Reschedule Items",
            "Tool: <code>reschedule_task</code> &middot; Relative date parsing & fuzzy title resolution",
            "resched",
            [
                "Move my urgent tasks due today to tomorrow at 5pm",
                "Reschedule the task 'Implement OAuth2 login' to next Monday at 10am",
                "Postpone all overdue tasks by 3 days",
                "Move the next upcoming task to Friday at 2pm",
            ],
        ),
        (
            ":material/search: Semantic Search",
            "Tool: <code>search_tasks</code> &middot; ChromaDB semantic vector embeddings & natural language queries",
            "search",
            [
                "Find all tasks related to database optimization, migrations, or SQL performance",
                "Search for tasks concerning frontend UI styling and design system tokens",
                "Show me any work items tagged with #security or #auth",
                "Find all tasks with estimated effort greater than 3 hours",
            ],
        ),
        (
            ":material/target: Prioritization",
            "Capability: Autonomous Agent Reasoning &middot; Priority weighting & deadline urgency",
            "prio",
            [
                "What is the single most important task I should tackle right now and why?",
                "Rank my top 3 highest priority tasks by deadline urgency",
                "Which active tasks are currently at the greatest risk of missing their deadlines?",
                "If I have only 2 hours available today, which task provides the highest leverage?",
            ],
        ),
        (
            ":material/analytics: Workload Analytics",
            "Capability: Synthesized Workload Telemetry &middot; Status distribution & effort estimation",
            "analytics",
            [
                "Give me an executive summary of my total workload and priority breakdown",
                "How many tasks are in progress versus pending in my workspace?",
                "Break down my workload by tag and estimate total hours required",
                "Provide a sprint progress report on completed tasks versus remaining items",
            ],
        ),
    ]

    with st.expander(
        "Explore Prompt Library (6 Categories | 24 Ready-to-Run Prompts)",
        expanded=False,
        icon=":material/menu_book:",
    ):
        st.markdown(
            '<p style="font-size: 0.85rem; color: #AAAAAA; margin-bottom: 0.75rem;">'
            "Click <strong>Run</strong> on any prompt below to automatically send it to the AI Agent Studio."
            "</p>",
            unsafe_allow_html=True,
        )

        tabs = st.tabs([cat[0] for cat in prompt_categories])
        chat_icon = svg_icon("chat", size=15, color="#8DD017")

        for tab_obj, (_, desc_html, key_prefix, prompts) in zip(tabs, prompt_categories):
            with tab_obj:
                st.markdown(
                    f"<div style='font-size: 0.82rem; color: #8DD017; margin-bottom: 0.55rem;'>{desc_html}</div>",
                    unsafe_allow_html=True,
                )
                for idx, prompt_text in enumerate(prompts):
                    c_txt, c_btn = st.columns([4, 1])
                    with c_txt:
                        st.markdown(
                            f'<div style="display:flex; align-items:center; gap:0.5rem; color:#FFFFFF; font-size:0.9rem; padding-top:0.25rem;">'
                            f'{chat_icon}<span>&ldquo;{prompt_text}&rdquo;</span></div>',
                            unsafe_allow_html=True,
                        )
                    with c_btn:
                        if st.button(
                            "Run",
                            key=f"run_{key_prefix}_{idx}",
                            icon=":material/play_arrow:",
                            use_container_width=True,
                        ):
                            prompt_to_send = prompt_text

    # Chat history session storage
    if "agent_messages" not in st.session_state:
        st.session_state.agent_messages = [
            {
                "role": "assistant",
                "content": (
                    "Hello! I am your AI Task Management Agent orchestrated with LangGraph and "
                    "NVIDIA Nemotron (Super VL 120B / Lightning 30B / Ultra 550B). Use the Prompt Library above or ask me anything directly below."
                ),
                "tools_used": [],
                "provider": "nvidia",
            }
        ]

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # Render conversation using Material Symbols avatars
    for msg in st.session_state.agent_messages:
        role = msg["role"]
        avatar = ":material/person:" if role == "user" else ":material/smart_toy:"
        with st.chat_message(role, avatar=avatar):
            st.markdown(msg["content"])
            if msg.get("tools_used"):
                tools_html = " ".join([tool_badge(t) for t in msg["tools_used"]])
                st.markdown(
                    f"<div style='margin-top: 0.45rem; display:flex; flex-wrap:wrap; gap:0.35rem;'>{tools_html}</div>",
                    unsafe_allow_html=True,
                )
            if role == "assistant" and msg.get("provider"):
                st.markdown(
                    f"<div style='font-size: 0.75rem; color: #AAAAAA; margin-top: 0.3rem; font-family: monospace;'>Provider: {msg.get('provider')} | Prompt: {active_version}</div>",
                    unsafe_allow_html=True,
                )

    user_input = st.chat_input("Ask the AI agent to manage, reschedule, or analyze your tasks...")
    active_prompt = prompt_to_send or user_input

    if active_prompt:
        st.session_state.agent_messages.append({"role": "user", "content": active_prompt})

        history = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.agent_messages[:-1]
        ]

        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(active_prompt)

        with st.chat_message("assistant", avatar=":material/smart_toy:"):
            with st.spinner("Orchestrator processing tool calls..."):
                resp = api_client.agent_chat(active_prompt, history=history)

            output_text = resp.get("output", "I processed your request.")
            tools_used = resp.get("tools_used", [])
            provider = resp.get("provider") or resp.get("model_provider", "nvidia")
            model_used = resp.get("model")
            provider_display = f"{provider} ({model_used})" if model_used else provider

            st.markdown(output_text)
            if tools_used:
                tools_html = " ".join([tool_badge(t) for t in tools_used])
                st.markdown(
                    f"<div style='margin-top: 0.45rem; display:flex; flex-wrap:wrap; gap:0.35rem;'>{tools_html}</div>",
                    unsafe_allow_html=True,
                )

            st.markdown(
                f"<div style='font-size: 0.75rem; color: #AAAAAA; margin-top: 0.3rem; font-family: monospace;'>Provider: {provider_display} | Prompt: {active_version}</div>",
                unsafe_allow_html=True,
            )

            st.session_state.agent_messages.append(
                {
                    "role": "assistant",
                    "content": output_text,
                    "tools_used": tools_used,
                    "provider": provider_display,
                }
            )

            st.rerun()
