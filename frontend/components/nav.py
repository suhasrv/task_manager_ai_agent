import streamlit as st
from typing import List, Dict, Any
from frontend.components.icons import brand_hex_logo, svg_icon, shape_badge, compact_html


NAV_ITEMS = [
    ("Dashboard", "dashboard"),
    ("Task Board", "view_kanban"),
    ("Schedule & Calendar", "calendar_month"),
    ("AI Agent Studio", "smart_toy"),
    ("Create Task", "add_task"),
    ("Semantic Search", "search"),
    ("System Logs", "terminal"),
    ("Settings", "settings"),
]


def render_sidebar(api_client, tasks: List[Dict[str, Any]]) -> str:
    """
    Render branded sidebar navigation using geometric hexagon mark, Denora display
    typography, Moduley signature accent, live health pulse dot, and Material icons.
    """
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Dashboard"

    # 1. Geometric Branding Header
    st.sidebar.markdown(
        compact_html(
            f"""
            <div style="margin-bottom: 1.15rem;">
                <div style="display: flex; align-items: center; gap: 0.75rem;">
                    {brand_hex_logo(size=40)}
                    <div>
                        <div class="brand-wordmark" style="font-weight: 700; font-size: 1.25rem; line-height: 1.05; background: linear-gradient(135deg, #FFFFFF 0%, #8DD017 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                            TASK AGENT
                        </div>
                        <div class="font-script-accent" style="font-size: 0.95rem; color: #AAAAAA; margin-top: 0.1rem;">
                            Studio Edition
                        </div>
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # 2. Concentric Geometric Health Indicator
    is_healthy = api_client.check_health()
    dot_cls = "online" if is_healthy else "offline"
    status_text = "Backend Online" if is_healthy else "Backend Offline"

    st.sidebar.markdown(
        compact_html(
            f"""
            <div class="health-pill">
                <span class="geo-pulse-dot {dot_cls}" aria-hidden="true"></span>
                <span style="font-size: 0.75rem; font-weight: 600; color: #AAAAAA;">{status_text}</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # 3. SaaS Icon Navigation Buttons
    st.sidebar.markdown(
        "<div style='font-size: 0.7rem; font-weight: 700; color: #5E5C63; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.45rem;'>Workspace</div>",
        unsafe_allow_html=True,
    )

    current_page = st.session_state["active_page"]
    for label, icon_name in NAV_ITEMS:
        is_active = current_page == label
        if st.sidebar.button(
            label,
            key=f"nav_{label.lower().replace(' ', '_').replace('&', '')}",
            icon=f":material/{icon_name}:",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state["active_page"] = label
            st.rerun()

    # 4. Quick Metrics Glance with Geometric Shape Markers
    if tasks:
        st.sidebar.markdown("---")
        st.sidebar.markdown(
            "<div style='font-size: 0.72rem; font-weight: 700; color: #5E5C63; text-transform: uppercase; letter-spacing: 0.07em; margin-bottom: 0.5rem;'>Workspace Quick Glance</div>",
            unsafe_allow_html=True,
        )
        pending_cnt = len([t for t in tasks if t.get("status") == "pending"])
        urgent_cnt = len(
            [
                t
                for t in tasks
                if (t.get("priority") == "urgent" and t.get("status") != "completed")
            ]
        )

        pending_shape = shape_badge("diamond", "#AAAAAA", size=9)
        urgent_shape = shape_badge("triangle", "#FB7185", size=9)

        st.sidebar.markdown(
            compact_html(
                f"""
                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.85rem; margin-bottom: 0.45rem;">
                    <span style="color: #AAAAAA; display:inline-flex; align-items:center; gap:0.4rem;">{pending_shape} Pending Tasks</span>
                    <span style="font-weight: 700; color: #FFFFFF; font-variant-numeric: tabular-nums;">{pending_cnt}</span>
                </div>
                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.85rem;">
                    <span style="color: #AAAAAA; display:inline-flex; align-items:center; gap:0.4rem;">{urgent_shape} Urgent Deadlines</span>
                    <span style="font-weight: 700; color: #FB7185; font-variant-numeric: tabular-nums;">{urgent_cnt}</span>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    # 5. Demo Protection Action & Sidebar Telemetry Footer
    st.sidebar.markdown("---")
    if st.sidebar.button(
        "Reset Demo Data",
        key="sidebar_reset_demo_btn",
        icon=":material/restart_alt:",
        use_container_width=True,
        help="Restore clean starter demo tasks in Supabase and reseed ChromaDB.",
    ):
        res = api_client.reset_demo_data() if hasattr(api_client, "reset_demo_data") else {}
        if res.get("status") == "reset":
            st.cache_data.clear()
            st.toast(
                f"Demo workspace reset ({res.get('seeded', 0)} starter tasks).",
                icon=":material/check_circle:",
            )
            st.rerun()
        else:
            st.sidebar.error("Failed to reset demo data.", icon=":material/error:")

    eng_icon = svg_icon("hub", size=14, color="#8DD017")
    prov_icon = svg_icon("neurology", size=14, color="#AAAAAA")
    ver_icon = svg_icon("label", size=14, color="#AAAAAA")

    st.sidebar.markdown(
        compact_html(
            f"""
            <div style="font-size: 0.74rem; color: #AAAAAA; line-height: 1.75;">
                <div style="display:flex; align-items:center; gap:0.4rem;">{eng_icon} <span>Engine: <strong style="color:#FFFFFF;">LangGraph StateGraph</strong></span></div>
                <div style="display:flex; align-items:center; gap:0.4rem;">{prov_icon} <span>Provider: <strong style="color:#FFFFFF;">NVIDIA NIM (3-Tier Nemotron)</strong></span></div>
                <div style="display:flex; align-items:center; gap:0.4rem;">{ver_icon} <span>Prompt: <strong style="color:#FFFFFF;">v2.0.0 (Structured)</strong></span></div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    return st.session_state["active_page"]
