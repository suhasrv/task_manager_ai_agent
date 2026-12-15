import html
import json
import streamlit as st
from frontend.components.cards import render_kpi_card
from frontend.components.icons import (
    render_page_header,
    render_html,
    svg_icon,
    shape_badge,
)


_LEVEL_STYLE = {
    "CRITICAL": ("rose", "#FB7185", "diamond", "rgba(251, 113, 133, 0.45)", "rgba(244, 63, 94, 0.16)"),
    "ERROR": ("rose", "#FB7185", "diamond", "rgba(251, 113, 133, 0.45)", "rgba(244, 63, 94, 0.16)"),
    "WARNING": ("amber", "#FBBF24", "triangle", "rgba(251, 191, 36, 0.4)", "rgba(245, 158, 11, 0.15)"),
    "INFO": ("green", "#8DD017", "circle", "rgba(118, 185, 0, 0.4)", "rgba(118, 185, 0, 0.12)"),
}


def _render_incident_card(entry: dict, idx: int) -> None:
    """Render one structured WHERE / WHEN / WHAT diagnostic card."""
    level = (entry.get("level") or "INFO").upper()
    layer = (entry.get("layer") or "backend").upper()
    timestamp = entry.get("timestamp", "")
    req_id = entry.get("request_id", "-")
    event_name = entry.get("event", "event")
    where = entry.get("where") or {}
    what = entry.get("what") or {}

    method = where.get("method", "")
    endpoint = where.get("endpoint", "")
    source = where.get("source", "")
    location = where.get("location", "")

    message = what.get("message", "")
    status_code = what.get("status_code")
    duration_ms = what.get("duration_ms")
    error_type = what.get("error_type", "")
    detail = what.get("detail")
    tb_text = what.get("traceback", "")

    _, color, shape_name, border_col, bg_col = _LEVEL_STYLE.get(
        level, ("green", "#8DD017", "circle", "rgba(118, 185, 0, 0.4)", "rgba(118, 185, 0, 0.12)")
    )

    layer_color = "#FFFFFF" if layer == "BACKEND" else "#8DD017"
    layer_icon = svg_icon("dns" if layer == "BACKEND" else "palette", size=12, color=layer_color)
    shape_html = shape_badge(shape_name, color=color, size=9)
    clock_icon = svg_icon("schedule", size=13, color="#AAAAAA")
    pin_icon = svg_icon("terminal", size=13, color="#8DD017")

    route_display = f"{method} {endpoint}".strip() or event_name
    status_pill = (
        f'<span class="mono-id" style="color: {color}; border-color: {border_col}; background: {bg_col};">'
        f"HTTP {status_code}</span>"
        if status_code is not None
        else ""
    )
    dur_pill = (
        f'<span class="mono-id" style="color: #AAAAAA;">{duration_ms} ms</span>'
        if duration_ms is not None
        else ""
    )
    err_type_pill = (
        f'<span class="mono-id" style="color: #FDA4AF; border-color: rgba(251, 113, 133, 0.35);">{html.escape(str(error_type))}</span>'
        if error_type
        else ""
    )

    where_line_parts = [p for p in [source, location] if p]
    where_line = " | ".join(html.escape(p) for p in where_line_parts) or "System Runtime"

    border_left = f"3px solid {color}"
    render_html(
        f"""
        <div class="task-item-card" style="border-left: {border_left}; margin-bottom: 0.65rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.45rem;">
                <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem;">
                    <span class="badge-pill" style="color: {color}; border: 1px solid {border_col}; background: {bg_col};">
                        {shape_html}<span>{level}</span>
                    </span>
                    <span class="mono-id" style="color: {layer_color}; border-color: rgba(255, 255, 255, 0.14);">
                        {layer_icon}<span>{layer}</span>
                    </span>
                    {status_pill}
                    {dur_pill}
                    {err_type_pill}
                </div>
                <span class="mono-id" style="color: #AAAAAA;">{html.escape(str(req_id))}</span>
            </div>
            <div style="font-size: 0.96rem; font-weight: 700; color: #FFFFFF; margin-bottom: 0.35rem;">
                {html.escape(str(message))}
            </div>
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.5rem; font-size: 0.8rem; color: #AAAAAA;">
                <span style="display:inline-flex; align-items:center; gap:0.35rem;">{pin_icon}<span><strong>Where:</strong> {html.escape(route_display)} &mdash; {where_line}</span></span>
                <span style="display:inline-flex; align-items:center; gap:0.3rem; color: #AAAAAA; font-family: var(--font-mono);">{clock_icon}<span>{html.escape(str(timestamp).replace("T", " "))}</span></span>
            </div>
        </div>
        """
    )

    if detail or tb_text:
        with st.expander(f"Inspect Details & Traceback ({req_id} | #{idx + 1})", icon=":material/code:"):
            if detail:
                st.markdown("**Structured Context / Detail:**")
                if isinstance(detail, (dict, list)):
                    st.code(json.dumps(detail, indent=2), language="json")
                else:
                    st.code(str(detail), language="text")
            if tb_text:
                st.markdown("**Source Traceback:**")
                st.code(tb_text, language="python")


def render_logs_view(api_client) -> None:
    """
    Render unified Backend + Frontend Endpoint Logs & Failure Diagnostics Console.
    """
    render_page_header(
        title="System Logs & Diagnostics",
        subtitle="End-to-end endpoint audit trail pinpointing where, when, and what failed across frontend and backend.",
        icon_name="terminal",
        variant="teal",
        eyebrow="Observability Console",
    )

    # Filter & Control Bar
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.2, 2.0, 0.9, 1.0])
    with f1:
        layer_filter = st.selectbox(
            "Layer",
            ["All", "Backend", "Frontend"],
            label_visibility="collapsed",
        )
    with f2:
        level_filter = st.selectbox(
            "Severity",
            ["All", "ERROR", "WARNING", "INFO"],
            label_visibility="collapsed",
        )
    with f3:
        search_q = st.text_input(
            "Search logs",
            placeholder="Filter by endpoint, request ID, error type, or text...",
            label_visibility="collapsed",
        )
    with f4:
        if st.button("Refresh", icon=":material/refresh:", use_container_width=True):
            st.rerun()
    with f5:
        if st.button("Clear Logs", icon=":material/delete_sweep:", use_container_width=True):
            api_client.clear_logs()
            st.toast("System logs cleared.", icon=":material/check_circle:")
            st.rerun()

    data = api_client.get_logs(
        layer=None if layer_filter == "All" else layer_filter.lower(),
        level=None if level_filter == "All" else level_filter.upper(),
        search=search_q,
        limit=100,
    )
    summary = data.get("summary") or {}
    events = data.get("events") or []
    retention = data.get("retention") or {}
    max_cap = retention.get("max_entries", 30)
    ttl_min = retention.get("retention_minutes", 30)

    # 4 KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Active Logs", f"{summary.get('total', len(events))} / {max_cap}", variant="total")
    with k2:
        render_kpi_card("Endpoint Errors", summary.get("errors", 0), variant="urgent")
    with k3:
        render_kpi_card("Warnings & 4xx", summary.get("warnings", 0), variant="pending")
    with k4:
        render_kpi_card("Avg Latency", f"{summary.get('avg_latency_ms', 0)} ms", variant="progress")

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    render_html(
        f"""
        <div style="font-size: 0.85rem; color: #AAAAAA; margin-bottom: 0.85rem; display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
            <span>Showing <strong>{len(events)}</strong> newest entries &middot; Auto-purging logs over <strong>{max_cap}</strong> items or <strong>{ttl_min} min</strong></span>
            <span style="font-family: var(--font-mono); color: #5E5C63;">Files: logs/events.jsonl | logs/backend.log | logs/frontend.log</span>
        </div>
        """
    )

    if not events:
        render_html(
            """
            <div class="glass-panel" style="text-align: center; padding: 2.5rem 1rem;">
                <p style="color: #AAAAAA; margin: 0;">No log events match the selected filters yet. Interact with endpoints or trigger an action to inspect telemetry.</p>
            </div>
            """
        )
    else:
        for idx, entry in enumerate(events):
            _render_incident_card(entry, idx)
