import html
import streamlit as st
from typing import List, Dict, Any
from frontend.components.cards import render_kpi_card, render_task_card
from frontend.components.icons import (
    render_page_header,
    section_heading,
    svg_icon,
    icon_squircle,
    shape_badge,
    render_html,
)


def render_dashboard_view(api_client, tasks: List[Dict[str, Any]]) -> None:
    """
    Render executive dashboard with high-level KPIs, progress velocity,
    priority breakdown, and active task spotlight.
    """
    render_page_header(
        title="Executive Dashboard",
        subtitle="Real-time task velocity, priority distribution, and active workload telemetry.",
        icon_name="dashboard",
        variant="teal",
        eyebrow="Workspace Telemetry",
    )

    total_tasks = len(tasks)
    in_progress = len([t for t in tasks if t.get("status") == "in_progress"])
    pending = len([t for t in tasks if t.get("status") == "pending"])
    completed = len([t for t in tasks if t.get("status") == "completed"])
    urgent = len(
        [
            t
            for t in tasks
            if (t.get("priority") in ("urgent", "high"))
            and t.get("status") != "completed"
        ]
    )

    # 5 Geometric KPI cards
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Total Workload", total_tasks, variant="total")
    with c2:
        render_kpi_card("In Progress", in_progress, variant="progress")
    with c3:
        render_kpi_card("Pending Queue", pending, variant="pending")
    with c4:
        render_kpi_card("Completed", completed, variant="completed")
    with c5:
        render_kpi_card("Urgent Action", urgent, variant="urgent")

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # Velocity & Completion Progress Bar
    completion_rate = int((completed / total_tasks * 100)) if total_tasks > 0 else 0
    vel_icon = svg_icon("rocket_launch", size=18, color="#8DD017")
    render_html(
        f"""
        <div class="glass-panel" style="margin-bottom: 1.35rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.6rem; gap: 0.75rem;">
                <span style="font-weight: 700; color: #FFFFFF; font-size: 1rem; display:inline-flex; align-items:center; gap:0.5rem;">
                    {vel_icon}<span>Sprint Completion Velocity</span>
                </span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.92rem; color: #8DD017; font-weight: 700;">
                    {completed} of {total_tasks} Tasks Finished ({completion_rate}%)
                </span>
            </div>
            <div style="background: rgba(38, 38, 38, 0.85); border-radius: 9999px; height: 11px; width: 100%; overflow: hidden; border: 1px solid rgba(255, 255, 255, 0.08);">
                <div style="background: linear-gradient(90deg, #76B900 0%, #8DD017 100%); height: 100%; width: {completion_rate}%; border-radius: 9999px; transition: width 0.5s ease-in-out;"></div>
            </div>
        </div>
        """
    )

    col_left, col_right = st.columns([1, 1])

    with col_left:
        priority_specs = [
            ("urgent", "diamond", "#FB7185"),
            ("high", "triangle", "#FBBF24"),
            ("medium", "hexagon", "#8DD017"),
            ("low", "circle", "#AAAAAA"),
        ]
        rows_html = []
        for p_name, shape_name, color in priority_specs:
            count = len([t for t in tasks if t.get("priority") == p_name])
            pct = int((count / total_tasks * 100)) if total_tasks > 0 else 0
            shape_html = shape_badge(shape_name, color=color, size=9)
            rows_html.append(
                f"""
                <div style="margin-bottom: 0.8rem;">
                    <div style="display: flex; justify-content: space-between; font-size: 0.84rem; margin-bottom: 0.25rem;">
                        <span style="color: #FFFFFF; text-transform: uppercase; font-weight: 600; letter-spacing: 0.05em; display:inline-flex; align-items:center; gap:0.4rem;">
                            {shape_html}<span>{p_name}</span>
                        </span>
                        <span style="color: #AAAAAA; font-family: 'JetBrains Mono', monospace;">{count} items ({pct}%)</span>
                    </div>
                    <div style="background: rgba(38, 38, 38, 0.85); border-radius: 9999px; height: 6px; width: 100%; overflow: hidden;">
                        <div style="background: {color}; height: 100%; width: {pct}%; border-radius: 9999px;"></div>
                    </div>
                </div>
                """
            )
        render_html(
            f"""
            <div class="glass-panel" style="height: 100%;">
                {section_heading("Priority Breakdown", "track_changes", color="#FFFFFF", shape_color="#8DD017")}
                {"".join(rows_html)}
            </div>
            """
        )

    with col_right:
        tag_counts: Dict[str, int] = {}
        for t in tasks:
            for tag in t.get("tags") or []:
                clean = tag.strip().lower()
                if clean:
                    tag_counts[clean] = tag_counts.get(clean, 0) + 1

        if tag_counts:
            sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            tag_svg = svg_icon("label", size=13, color="#8DD017")
            chips_html = "".join(
                [
                    f'<span class="tag-chip" style="font-size: 0.84rem; padding: 0.35rem 0.65rem; margin: 0.2rem;">'
                    f'{tag_svg}<span>{html.escape(tag)}</span> <strong style="color: #8DD017;">({count})</strong></span>'
                    for tag, count in sorted_tags
                ]
            )
            tags_body = f'<div style="display: flex; flex-wrap: wrap; gap: 0.25rem;">{chips_html}</div>'
        else:
            tags_body = "<p style='color: #AAAAAA; font-style: italic;'>No tags recorded across tasks yet.</p>"

        render_html(
            f"""
            <div class="glass-panel" style="height: 100%;">
                {section_heading("Taxonomy & Tags", "sell", color="#FFFFFF", shape_color="#8DD017")}
                {tags_body}
            </div>
            """
        )

    st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)

    # Active Work Spotlight
    st.markdown(
        section_heading("Active Work Items (Needs Attention)", "local_fire_department", color="#FB7185"),
        unsafe_allow_html=True,
    )

    active_tasks = [t for t in tasks if t.get("status") != "completed"]
    priority_order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    active_tasks.sort(
        key=lambda t: priority_order.get((t.get("priority") or "medium").lower(), 4)
    )

    spotlight = active_tasks[:4]

    if spotlight:
        cols = st.columns(2)
        for i, task in enumerate(spotlight):
            with cols[i % 2]:
                render_task_card(task, api_client=api_client, show_actions=True)
    else:
        render_html(
            f"""
            <div class="glass-panel" style="text-align: center; padding: 2.5rem 1rem;">
                <div style="margin-bottom: 0.75rem;">{icon_squircle("celebration", variant="emerald", size=28, box_cls="hero-badge")}</div>
                <div class="font-editorial-script" style="font-size: 2rem; color: #8DD017; line-height: 1.1;">Inbox Zero</div>
                <p style="color: #AAAAAA; font-size: 0.9rem; margin-top: 0.45rem;">All tasks have been completed. Use the sidebar to create new work items or ask the AI agent.</p>
            </div>
            """
        )
