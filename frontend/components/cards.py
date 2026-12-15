import html
import streamlit as st
from typing import Dict, Any, Optional, Callable
from frontend.components.badges import priority_badge, status_pill, tag_chip, mono_id_pill
from frontend.components.icons import svg_icon, icon_squircle, shape_badge, render_html


_KPI_VARIANTS = {
    "total": ("layers", "sky", "hexagon"),
    "progress": ("sync", "indigo", "diamond"),
    "inprogress": ("sync", "indigo", "diamond"),
    "pending": ("schedule", "amber", "pentagon"),
    "completed": ("check_circle", "emerald", "circle"),
    "urgent": ("priority_high", "rose", "triangle"),
}


def format_date_str(due_date: Optional[str]) -> str:
    """Return formatted due date string with SVG calendar icon."""
    cal_svg = svg_icon("calendar_month", size=14, color="#AAAAAA")
    if not due_date:
        return f'<span class="ui-meta-item">{cal_svg}<span>No due date</span></span>'
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(due_date.replace("Z", "+00:00"))
        label = dt.strftime("%b %d, %Y")
    except Exception:
        label = str(due_date)[:10]
    return f'<span class="ui-meta-item">{cal_svg}<span>Due: {label}</span></span>'


def render_kpi_card(title: str, value: Any, variant: str = "total") -> None:
    """Render a styled KPI metric card with geometric icon squircle and corner shape."""
    icon_name, sq_variant, bg_shape = _KPI_VARIANTS.get(
        variant, ("layers", "sky", "hexagon")
    )
    squircle_html = icon_squircle(icon_name, variant=sq_variant, size=18)
    bg_geo_html = shape_badge(bg_shape, color="#FFFFFF", size=72, filled=True)

    render_html(
        f"""
        <div class="stat-card {variant}">
            <div class="stat-card-geo-bg">{bg_geo_html}</div>
            <div class="stat-card-top">
                <div class="stat-label">{html.escape(str(title))}</div>
                {squircle_html}
            </div>
            <div class="stat-number">{html.escape(str(value))}</div>
        </div>
        """
    )


def render_task_card(
    task: Dict[str, Any],
    api_client=None,
    show_actions: bool = True,
    selectable: bool = False,
    is_selected: bool = False,
    checkbox_key: Optional[str] = None,
    on_select_toggle: Optional[Callable[[str, bool], None]] = None,
) -> None:
    """Render a single task as a modern glassmorphic card with SVG icons and actions."""
    task_id = task.get("id", "")
    title = task.get("title", "Untitled Task")
    description = task.get("description", "")
    priority = task.get("priority", "medium")
    status = task.get("status", "pending")
    due_date = task.get("due_date")
    tags = task.get("tags") or []
    estimated_hours = task.get("estimated_hours")

    tags_html = "".join([tag_chip(t) for t in tags]) if tags else ""
    tags_section = (
        f'<div style="display: flex; flex-wrap: wrap; margin-top: 0.15rem;">{tags_html}</div>'
        if tags_html
        else ""
    )
    timer_svg = svg_icon("timer", size=14, color="#AAAAAA")
    est_html = (
        f'<span style="display:inline-flex;align-items:center;gap:0.25rem;">{timer_svg}<span>{estimated_hours}h</span></span>'
        if estimated_hours
        else "<span></span>"
    )
    safe_title = html.escape(str(title or "Untitled Task"))
    if description:
        safe_desc = html.escape(str(description)).replace("\r\n", "\n").replace("\n", "<br/>")
    else:
        safe_desc = '<em style="color: #5E5C63;">No description provided</em>'

    if selectable and checkbox_key:
        checked = st.checkbox(
            f"Select: {title}",
            value=is_selected,
            key=checkbox_key,
            label_visibility="visible",
        )
        if on_select_toggle and checked != is_selected:
            on_select_toggle(task_id, checked)

    card_cls = "task-item-card task-selected" if is_selected else "task-item-card"

    render_html(
        f"""
        <div class="{card_cls}">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.45rem;">
                <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem;">
                    {priority_badge(priority)}
                    {status_pill(status)}
                </div>
                {mono_id_pill(task_id)}
            </div>
            <div style="font-size: 1.05rem; font-weight: 700; color: #FFFFFF; margin-top: 0.35rem; margin-bottom: 0.35rem;">
                {safe_title}
            </div>
            <div style="font-size: 0.85rem; color: #AAAAAA; margin-bottom: 0.65rem; line-height: 1.45;">
                {safe_desc}
            </div>
            <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; color: #AAAAAA;">
                {format_date_str(due_date)}
                {est_html}
            </div>
            {tags_section}
        </div>
        """
    )

    if show_actions and api_client:
        del_confirm_key = f"del_confirm_{task_id}"
        action_uid = checkbox_key or task_id

        if st.session_state.get(del_confirm_key, False):
            st.warning(f"Confirm deletion of '{title}'?", icon=":material/warning:")
            with st.container(key=f"card_actions_confirm_{action_uid}"):
                c1, c2 = st.columns([1.45, 1.0], gap="small")
                with c1:
                    if st.button(
                        "Confirm Delete",
                        key=f"do_del_{task_id}",
                        type="primary",
                        icon=":material/delete:",
                        use_container_width=True,
                    ):
                        try:
                            api_client.delete_task(task_id)
                            st.session_state[del_confirm_key] = False
                            st.success("Task deleted.", icon=":material/check_circle:")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}", icon=":material/error:")
                with c2:
                    if st.button(
                        "Cancel",
                        key=f"cancel_del_{task_id}",
                        icon=":material/close:",
                        use_container_width=True,
                    ):
                        st.session_state[del_confirm_key] = False
                        st.rerun()
        else:
            with st.container(key=f"card_actions_{action_uid}"):
                col_a, col_b, col_c = st.columns([1.22, 1.12, 0.96], gap="small")
                with col_a:
                    if status == "pending":
                        if st.button(
                            "Start",
                            key=f"btn_start_{task_id}",
                            icon=":material/play_arrow:",
                            use_container_width=True,
                        ):
                            api_client.update_task(task_id, {"status": "in_progress"})
                            st.rerun()
                    elif status == "in_progress":
                        if st.button(
                            "Complete",
                            key=f"btn_done_{task_id}",
                            type="primary",
                            icon=":material/check_circle:",
                            use_container_width=True,
                        ):
                            api_client.update_task(task_id, {"status": "completed"})
                            st.rerun()
                    elif status == "completed":
                        if st.button(
                            "Reopen",
                            key=f"btn_reopen_{task_id}",
                            icon=":material/replay:",
                            use_container_width=True,
                        ):
                            api_client.update_task(task_id, {"status": "pending"})
                            st.rerun()

                with col_b:
                    if st.button(
                        "Copy ID",
                        key=f"btn_copy_{task_id}",
                        icon=":material/content_copy:",
                        use_container_width=True,
                    ):
                        st.toast(f"Copied ID: {task_id}", icon=":material/content_copy:")

                with col_c:
                    if st.button(
                        "Delete",
                        key=f"btn_del_{task_id}",
                        icon=":material/delete:",
                        use_container_width=True,
                    ):
                        st.session_state[del_confirm_key] = True
                        st.rerun()
