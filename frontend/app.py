import html
import sys
from pathlib import Path

# Ensure project root is at front of sys.path so 'frontend' and shared logger are always resolvable
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import streamlit as st

# 1. Page Configuration (Must be first Streamlit call)
st.set_page_config(
    page_title="Task Manager Agent Studio",
    page_icon=":material/bolt:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 2. Imports from atomic modules
from frontend.utils.client_logger import (
    extract_failure_location,
    format_traceback,
    record_event,
)
from frontend.api.client import APIClient, get_health
from frontend.components.icons import (
    get_embedded_fonts_css,
    icon_squircle,
    render_html,
)
from frontend.components.nav import render_sidebar
from frontend.views.dashboard import render_dashboard_view
from frontend.views.task_board import render_task_board_view
from frontend.views.schedule import render_schedule_view
from frontend.views.agent_studio import render_agent_studio_view
from frontend.views.create_task import render_create_task_view
from frontend.views.search import render_search_view
from frontend.views.logs import render_logs_view
from frontend.views.settings import render_settings_view


def load_theme_and_fonts() -> None:
    """Inject embedded .assets font-face rules and NVIDIA Hardware Dark Glassmorphism CSS."""
    fonts_css = get_embedded_fonts_css()
    css_path = Path(__file__).parent / "assets" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    st.markdown(f"<style>\n{fonts_css}\n{theme_css}\n</style>", unsafe_allow_html=True)


load_theme_and_fonts()


def main() -> None:
    api_client = APIClient()

    try:
        tasks = api_client.list_tasks()
    except Exception:
        tasks = []

    active_page = render_sidebar(api_client, tasks)

    if not get_health(api_client.base_url):
        render_html(
            f"""
            <div class="stat-card urgent" style="margin-bottom: 1.5rem; display:flex; align-items:center; gap:0.85rem;">
                {icon_squircle("warning", variant="rose", size=20)}
                <div>
                    <div style="font-weight: 700; color: #FFFFFF; font-size: 1.02rem;">
                        Backend Service Offline or Starting
                    </div>
                    <div style="color: #FDA4AF; font-size: 0.85rem; margin-top: 0.2rem;">
                        Cannot connect to FastAPI backend at <code>{html.escape(api_client.base_url)}</code>.
                        Please ensure the backend server is running or waking up.
                    </div>
                </div>
            </div>
            """
        )

    routes = {
        "Dashboard": lambda: render_dashboard_view(api_client, tasks),
        "Task Board": lambda: render_task_board_view(api_client, tasks),
        "Schedule & Calendar": lambda: render_schedule_view(api_client, tasks),
        "AI Agent Studio": lambda: render_agent_studio_view(api_client),
        "Create Task": lambda: render_create_task_view(api_client),
        "Semantic Search": lambda: render_search_view(api_client),
        "System Logs": lambda: render_logs_view(api_client),
        "Settings": lambda: render_settings_view(api_client, tasks),
    }
    handler = routes.get(active_page, routes["Dashboard"])

    try:
        handler()
    except Exception as exc:
        # Streamlit internal rerun/stop signals must pass through untouched
        if exc.__class__.__name__ in ("RerunException", "StopException"):
            raise
        location = extract_failure_location(exc)
        tb_text = format_traceback(exc)
        incident = record_event(
            layer="frontend",
            level="ERROR",
            event="ui_view_crash",
            message=f"View '{active_page}' crashed ({type(exc).__name__}): {exc}",
            source=f"UI View: {active_page}",
            location=location,
            error_type=type(exc).__name__,
            detail=str(exc),
            tb=tb_text,
        )
        render_html(
            f"""
            <div class="stat-card urgent" style="margin-top: 1rem;">
                <div style="display:flex; align-items:center; gap:0.75rem; margin-bottom:0.4rem;">
                    {icon_squircle("bug_report", variant="rose", size=20)}
                    <div>
                        <div style="font-weight: 700; color: #FFFFFF; font-size: 1.05rem;">
                            Unexpected UI Error in {html.escape(active_page)}
                        </div>
                        <div style="color: #FDA4AF; font-size: 0.84rem;">
                            Incident ID: <code>{incident['id']}</code> | Where: <code>{html.escape(location)}</code>
                        </div>
                    </div>
                </div>
                <div style="color: #FFFFFF; font-size: 0.9rem;">
                    {html.escape(f"{type(exc).__name__}: {exc}")}
                </div>
            </div>
            """
        )
        with st.expander("Inspect Crash Traceback", icon=":material/code:"):
            st.code(tb_text or str(exc), language="python")


if __name__ == "__main__":
    main()
