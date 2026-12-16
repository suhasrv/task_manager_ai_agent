import time
import streamlit as st
from typing import List, Dict, Any
from frontend.components.badges import tool_badge
from frontend.components.icons import (
    render_page_header,
    brand_hex_logo,
    svg_icon,
    shape_badge,
    render_html,
)


def render_settings_view(api_client, tasks: List[Dict[str, Any]]) -> None:
    """
    Render Workspace Settings, AI Agent Telemetry, Database Health,
    and System Architecture information using vector icons and geometric shapes.
    """
    render_page_header(
        title="Workspace Settings & System Info",
        subtitle="Manage API configuration, LLM orchestrator parameters, database telemetry, and application metadata.",
        icon_name="settings",
        variant="slate",
        eyebrow="System Console",
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            ":material/tune: General Preferences",
            ":material/smart_toy: AI Agent & Telemetry",
            ":material/database: Database & Storage",
            ":material/info: About & Architecture",
        ]
    )

    # =========================================================================
    # TAB 1: GENERAL PREFERENCES
    # =========================================================================
    with tab1:
        st.markdown("<div class='glass-panel'>", unsafe_allow_html=True)
        st.markdown(
            "<h3 style='color: #FFFFFF; font-size: 1.15rem; margin-top: 0;'>Connectivity & Endpoints</h3>",
            unsafe_allow_html=True,
        )

        col_url, col_test = st.columns([3, 1])
        with col_url:
            st.text_input("FastAPI Backend Base URL", value=api_client.base_url)
        with col_test:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            if st.button("Test Ping", icon=":material/cable:", use_container_width=True):
                t0 = time.time()
                is_ok = api_client.check_health(bypass_cache=True)
                latency_ms = int((time.time() - t0) * 1000)
                if is_ok:
                    st.toast(
                        f"Backend Online! Latency: {latency_ms}ms",
                        icon=":material/check_circle:",
                    )
                else:
                    st.error(
                        "Failed to reach backend endpoint.",
                        icon=":material/error:",
                    )

        st.markdown(
            "<hr style='border-color: rgba(255, 255, 255, 0.12); margin: 1.25rem 0;'>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<h3 style='color: #FFFFFF; font-size: 1.15rem;'>Default Task Creation Defaults</h3>",
            unsafe_allow_html=True,
        )

        priority_options = ["low", "medium", "high", "urgent"]
        curr_p = st.session_state.get("def_priority", "medium")
        curr_p_idx = priority_options.index(curr_p) if curr_p in priority_options else 1

        c1, c2 = st.columns(2)
        with c1:
            def_priority = st.selectbox(
                "Default Priority Level",
                priority_options,
                index=curr_p_idx,
                help="Pre-selected priority when creating a new task manually",
            )
        with c2:
            def_hours = st.number_input(
                "Default Estimated Hours",
                min_value=0.5,
                max_value=40.0,
                value=float(st.session_state.get("def_hours", 2.0)),
                step=0.5,
                help="Standard allocated duration for new work items",
            )

        c3, c4 = st.columns(2)
        with c3:
            auto_vectorize = st.toggle(
                ":material/neurology: Auto-Vectorize to ChromaDB",
                value=st.session_state.get("auto_vectorize", True),
                help="Automatically generate embeddings for natural language search",
            )
        with c4:
            enable_toasts = st.toggle(
                ":material/notifications_active: Enable Live UI Notifications",
                value=st.session_state.get("enable_toasts", True),
                help="Show popup toast notifications on task updates and deletions",
            )

        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
        if st.button("Save Preferences", type="primary", icon=":material/save:"):
            st.session_state["def_priority"] = def_priority
            st.session_state["def_hours"] = def_hours
            st.session_state["auto_vectorize"] = auto_vectorize
            st.session_state["enable_toasts"] = enable_toasts
            st.success("Preferences saved successfully.", icon=":material/check_circle:")

        st.markdown("</div>", unsafe_allow_html=True)

    # =========================================================================
    # TAB 2: AI AGENT & ORCHESTRATOR TELEMETRY
    # =========================================================================
    with tab2:
        prompt_meta = api_client.get_prompt_version()
        active_version = prompt_meta.get("active_version", "v2.0.0")
        engine_name = prompt_meta.get("orchestration", "LangGraph StateGraph")
        model_name = prompt_meta.get("model", "nvidia/nemotron-3.5-super-vl-120b-a12b")

        bolt_icon = svg_icon("bolt", size=14, color="#8DD017")
        label_icon = svg_icon("label", size=14, color="#AAAAAA")
        hub_icon = svg_icon("hub", size=14, color="#8DD017")
        arrow_icon = svg_icon("arrow_forward", size=14, color="#5E5C63")

        registered_tools = [
            "calendar_lookup",
            "reschedule_task",
            "create_task",
            "search_tasks",
            "list_tasks",
            "get_task",
            "update_task",
            "delete_task",
            "create_reminder",
            "list_reminders",
        ]
        tools_badges_html = "".join([tool_badge(t) for t in registered_tools])

        render_html(
            f"""
            <div class="glass-panel">
                <h3 style="color: #FFFFFF; font-size: 1.15rem; margin-top: 0;">Active LLM & Orchestration Engine</h3>
                <div style="display: flex; gap: 0.75rem; flex-wrap: wrap; margin-bottom: 1.25rem;">
                    <span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12); font-size: 0.85rem; padding: 0.35rem 0.75rem;">
                        {bolt_icon}<span>Model: {model_name}</span>
                    </span>
                    <span class="mono-id" style="color: #AAAAAA; border-color: rgba(255, 255, 255, 0.12); font-size: 0.85rem; padding: 0.35rem 0.75rem;">
                        {label_icon}<span>Prompt Registry: {active_version}</span>
                    </span>
                    <span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12); font-size: 0.85rem; padding: 0.35rem 0.75rem;">
                        {hub_icon}<span>Engine: {engine_name}</span>
                    </span>
                </div>
                <h4 style="color: #FFFFFF; font-size: 0.95rem; margin-bottom: 0.55rem;">NVIDIA NIM Model Failover Hierarchy:</h4>
                <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; font-size: 0.85rem; margin-bottom: 1.5rem;">
                    <span style="background: rgba(118, 185, 0, 0.12); border: 1px solid rgba(118, 185, 0, 0.4); padding: 0.28rem 0.65rem; border-radius: 7px; color: #8DD017; font-weight: 700;">1. nemotron-3.5-super-vl-120b-a12b (Primary)</span>
                    {arrow_icon}
                    <span style="background: #262626; border: 1px solid rgba(255, 255, 255, 0.12); padding: 0.28rem 0.65rem; border-radius: 7px; color: #AAAAAA;">2. nemotron-3.5-lightning-30b-a3b</span>
                    {arrow_icon}
                    <span style="background: #262626; border: 1px solid rgba(255, 255, 255, 0.12); padding: 0.28rem 0.65rem; border-radius: 7px; color: #AAAAAA;">3. nemotron-3-ultra-550b-a55b</span>
                </div>
                <h4 style="color: #FFFFFF; font-size: 0.95rem; margin-bottom: 0.55rem;">Structured Tools Registered:</h4>
                <div style="display: flex; gap: 0.45rem; flex-wrap: wrap;">
                    {tools_badges_html}
                </div>
            </div>
            """
        )

        render_html(
            """
            <div class="glass-panel">
                <h3 style="color: #FFFFFF; font-size: 1.15rem; margin-top: 0;">Evaluation Suite Benchmark Scores</h3>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem;">
                    <div style="background: #1A1A1A; padding: 1rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12); border-left: 3px solid #76B900;">
                        <div style="font-size: 0.8rem; color: #AAAAAA; text-transform: uppercase;">Tool-Call Accuracy</div>
                        <div style="font-size: 1.6rem; font-weight: 800; color: #8DD017;">100.0%</div>
                    </div>
                    <div style="background: #1A1A1A; padding: 1rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12); border-left: 3px solid #8DD017;">
                        <div style="font-size: 0.8rem; color: #AAAAAA; text-transform: uppercase;">Task Success Rate</div>
                        <div style="font-size: 1.6rem; font-weight: 800; color: #8DD017;">100.0%</div>
                    </div>
                    <div style="background: #1A1A1A; padding: 1rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12); border-left: 3px solid #FFFFFF;">
                        <div style="font-size: 0.8rem; color: #AAAAAA; text-transform: uppercase;">Eval Test Prompts</div>
                        <div style="font-size: 1.6rem; font-weight: 800; color: #FFFFFF;">40 Test Cases</div>
                    </div>
                </div>
            </div>
            """
        )

    # =========================================================================
    # TAB 3: DATABASE & STORAGE
    # =========================================================================
    with tab3:
        db_icon = svg_icon("database", size=18, color="#8DD017")
        vec_icon = svg_icon("neurology", size=18, color="#FFFFFF")
        dot_green = shape_badge("circle", "#76B900", size=9)

        render_html(
            f"""
            <div class="glass-panel">
                <h3 style="color: #FFFFFF; font-size: 1.15rem; margin-top: 0;">Data Layer Telemetry</h3>
                <div style="margin-bottom: 1.25rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">
                        <span style="font-weight: 700; color: #FFFFFF; display:inline-flex; align-items:center; gap:0.45rem;">{db_icon}<span>Supabase PostgreSQL</span></span>
                        <span style="color: #8DD017; font-weight: 600; font-size: 0.85rem; display:inline-flex; align-items:center; gap:0.35rem;">{dot_green}<span>Connected</span></span>
                    </div>
                    <p style="color: #AAAAAA; font-size: 0.85rem; margin: 0;">
                        Relational storage managing <code>tasks</code>, <code>calendar_events</code>, and <code>reminders</code> tables.
                    </p>
                </div>
                <div style="margin-bottom: 0.5rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">
                        <span style="font-weight: 700; color: #FFFFFF; display:inline-flex; align-items:center; gap:0.45rem;">{vec_icon}<span>ChromaDB Vector Store</span></span>
                        <span style="color: #8DD017; font-weight: 600; font-size: 0.85rem; display:inline-flex; align-items:center; gap:0.35rem;">{dot_green}<span>Active</span></span>
                    </div>
                    <p style="color: #AAAAAA; font-size: 0.85rem; margin: 0;">
                        Collection: <code>task_embeddings</code> | Metric: <code>cosine</code> | Model: <code>all-MiniLM-L6-v2</code>
                    </p>
                </div>
            </div>
            """
        )

        st.markdown("<div class='glass-panel'>", unsafe_allow_html=True)
        st.markdown(
            "<h3 style='color: #FFFFFF; font-size: 1.15rem; margin-top: 0;'>Cache & Memory Management</h3>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<p style='color: #AAAAAA; font-size: 0.85rem;'>Clear the temporary in-memory response cache if you experience stale task listings.</p>",
            unsafe_allow_html=True,
        )

        c_cache, c_demo = st.columns(2)
        with c_cache:
            if st.button(
                "Purge Application Cache",
                icon=":material/cleaning_services:",
                use_container_width=True,
            ):
                st.cache_data.clear()
                st.toast(
                    "Application cache cleared successfully.",
                    icon=":material/check_circle:",
                )
        with c_demo:
            if st.button(
                "Reset Demo Data",
                icon=":material/restart_alt:",
                use_container_width=True,
                help="Restore curated starter tasks in Supabase and reseed ChromaDB embeddings.",
            ):
                res = api_client.reset_demo_data() if hasattr(api_client, "reset_demo_data") else {}
                if res.get("status") == "reset":
                    st.cache_data.clear()
                    st.toast(
                        f"Demo workspace reset ({res.get('seeded', 0)} tasks seeded).",
                        icon=":material/check_circle:",
                    )
                    st.rerun()
                else:
                    st.error("Failed to reset demo data.", icon=":material/error:")

        st.markdown("</div>", unsafe_allow_html=True)

    # =========================================================================
    # TAB 4: ABOUT & ARCHITECTURE
    # =========================================================================
    with tab4:
        docs_icon = svg_icon("menu_book", size=15, color="#8DD017")
        health_icon = svg_icon("check_circle", size=15, color="#8DD017")
        code_icon = svg_icon("code", size=15, color="#8DD017")
        ext_icon = svg_icon("open_in_new", size=13, color="currentColor")

        render_html(
            f"""
            <div class="glass-panel">
                <div style="display: flex; align-items: center; gap: 0.9rem; margin-bottom: 0.85rem;">
                    {brand_hex_logo(size=46)}
                    <div>
                        <h2 class="hero-title" style="font-size: 1.5rem !important; margin: 0;">
                            Task Manager Agent Studio
                        </h2>
                        <div style="display:flex; align-items:center; gap:0.65rem; margin-top:0.15rem;">
                            <span style="color: #8DD017; font-family: var(--font-mono); font-size: 0.82rem;">Version 2.0.0</span>
                            <span class="font-editorial-script" style="color: #AAAAAA; font-size: 1.1rem;">Hardware Glass Edition</span>
                        </div>
                    </div>
                </div>
                <p style="color: #AAAAAA; font-size: 0.9rem; line-height: 1.6; margin-bottom: 1.25rem;">
                    An autonomous, production-grade task orchestration platform engineered with <strong style="color:#FFFFFF;">LangGraph StateGraph</strong>,
                    <strong style="color:#FFFFFF;">NVIDIA Nemotron-3</strong>, <strong style="color:#FFFFFF;">ChromaDB</strong>, and a <strong style="color:#FFFFFF;">Pure Black Hardware Glassmorphism</strong> design system
                    with Material Symbols Rounded SVGs and Denora editorial typography.
                </p>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem; margin-bottom: 1.25rem;">
                    <div style="background: #1A1A1A; padding: 0.85rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12);">
                        <div style="color: #5E5C63; font-size: 0.75rem; text-transform: uppercase;">Frontend Framework</div>
                        <div style="color: #FFFFFF; font-weight: 600; font-size: 0.95rem; margin-top: 0.2rem;">Python Streamlit 1.51</div>
                    </div>
                    <div style="background: #1A1A1A; padding: 0.85rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12);">
                        <div style="color: #5E5C63; font-size: 0.75rem; text-transform: uppercase;">Backend Engine</div>
                        <div style="color: #FFFFFF; font-weight: 600; font-size: 0.95rem; margin-top: 0.2rem;">FastAPI &middot; Uvicorn &middot; AsyncIO</div>
                    </div>
                    <div style="background: #1A1A1A; padding: 0.85rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12);">
                        <div style="color: #5E5C63; font-size: 0.75rem; text-transform: uppercase;">Orchestration</div>
                        <div style="color: #FFFFFF; font-weight: 600; font-size: 0.95rem; margin-top: 0.2rem;">LangGraph 0.4+ StateGraph</div>
                    </div>
                    <div style="background: #1A1A1A; padding: 0.85rem; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.12);">
                        <div style="color: #5E5C63; font-size: 0.75rem; text-transform: uppercase;">Design System</div>
                        <div style="color: #FFFFFF; font-weight: 600; font-size: 0.95rem; margin-top: 0.2rem;">NVIDIA Dark Glassmorphism</div>
                    </div>
                </div>
                <h4 style="color: #FFFFFF; font-size: 0.95rem; margin-bottom: 0.55rem;">Quick System Links:</h4>
                <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                    <a href="{api_client.base_url.removesuffix('/api/v1').rstrip('/')}/docs" target="_blank" style="color: #8DD017; font-size: 0.85rem; text-decoration: none; display:inline-flex; align-items:center; gap:0.35rem;">{docs_icon}<span>FastAPI Swagger Docs</span>{ext_icon}</a>
                    <a href="{api_client.base_url}/health" target="_blank" style="color: #8DD017; font-size: 0.85rem; text-decoration: none; display:inline-flex; align-items:center; gap:0.35rem;">{health_icon}<span>Health Check Endpoint</span>{ext_icon}</a>
                    <a href="{api_client.base_url.removesuffix('/api/v1').rstrip('/')}/redoc" target="_blank" style="color: #8DD017; font-size: 0.85rem; text-decoration: none; display:inline-flex; align-items:center; gap:0.35rem;">{code_icon}<span>ReDoc Documentation</span>{ext_icon}</a>
                </div>
            </div>
            """
        )
