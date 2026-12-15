import streamlit as st
from typing import List, Dict, Any
from frontend.components.cards import render_task_card
from frontend.components.batch_actions import render_batch_action_bar, get_selection_state
from frontend.components.icons import render_page_header, shape_badge, render_html


def render_task_board_view(api_client, tasks: List[Dict[str, Any]]) -> None:
    """
    Render Kanban columns or compact filterable list with live status transitions
    and batch deletion/multi-select operations.
    """
    render_page_header(
        title="Task Management Board",
        subtitle="Interactive Kanban board and granular list view with live status transitions.",
        icon_name="view_kanban",
        variant="indigo",
        eyebrow="Workflow Canvas",
    )

    # Filter & View Controls
    with st.container(key="tb_controls_bar"):
        ctrl_col1, ctrl_col2, ctrl_col3 = st.columns(
            [2.5, 1.15, 1.35], gap="small", vertical_alignment="center"
        )

        with ctrl_col1:
            view_mode = st.radio(
                "Display Mode",
                [":material/view_column: Columns (Kanban)", ":material/view_list: Compact List"],
                horizontal=True,
                label_visibility="collapsed",
            )

        with ctrl_col2:
            priority_filter = st.selectbox(
                "Filter Priority",
                ["All Priorities", "Urgent", "High", "Medium", "Low"],
                label_visibility="collapsed",
            )

        with ctrl_col3:
            search_filter = st.text_input(
                "Filter by title/tag",
                placeholder="Filter tasks by title or tag...",
                label_visibility="collapsed",
            )

    filtered = tasks
    if priority_filter != "All Priorities":
        filtered = [
            t
            for t in filtered
            if (t.get("priority") or "").lower() == priority_filter.lower()
        ]

    if search_filter.strip():
        q = search_filter.strip().lower()
        filtered = [
            t
            for t in filtered
            if q in (t.get("title") or "").lower()
            or q in (t.get("description") or "").lower()
            or any(q in tag.lower() for tag in (t.get("tags") or []))
        ]

    select_mode = render_batch_action_bar(filtered, api_client, view_prefix="tb")
    selected_ids = get_selection_state("tb")

    def toggle_select(tid: str, is_checked: bool):
        if is_checked:
            selected_ids.add(tid)
        else:
            selected_ids.discard(tid)

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    if "Kanban" in view_mode:
        columns_spec = [
            ("pending", "Pending Queue", "#AAAAAA", "circle", "rgba(255, 255, 255, 0.16)"),
            ("in_progress", "In Progress", "#8DD017", "diamond", "rgba(118, 185, 0, 0.4)"),
            ("completed", "Completed", "#76B900", "hexagon", "rgba(118, 185, 0, 0.4)"),
        ]

        cols = st.columns(3, gap="small")
        for col, (status_val, label, color, shape_name, border_col) in zip(cols, columns_spec):
            bucket = [t for t in filtered if t.get("status") == status_val]
            shape_html = shape_badge(shape_name, color=color, size=10)
            with col:
                render_html(
                    f"""
                    <div style="border-bottom: 2px solid {color}; padding-bottom: 0.55rem; margin-bottom: 1rem; display: flex; justify-content: space-between; align-items: center; gap: 0.4rem;">
                        <span style="font-weight: 700; color: #FFFFFF; font-size: 1.02rem; display:inline-flex; align-items:center; gap:0.45rem; white-space: nowrap;">
                            {shape_html}<span>{label}</span>
                        </span>
                        <span class="mono-id" style="color: {color}; border-color: {border_col};">{len(bucket)}</span>
                    </div>
                    """
                )
                if not bucket:
                    st.markdown(
                        f"<p style='color: #AAAAAA; font-style: italic;'>No {label.lower()} tasks.</p>",
                        unsafe_allow_html=True,
                    )
                for t in bucket:
                    tid = t.get("id", "")
                    render_task_card(
                        t,
                        api_client=api_client,
                        show_actions=True,
                        selectable=select_mode,
                        is_selected=(tid in selected_ids),
                        checkbox_key=f"tb_chk_{tid}",
                        on_select_toggle=toggle_select,
                    )
    else:
        render_html(
            f"""
            <div style="font-weight: 600; color: #AAAAAA; font-size: 0.9rem; margin-bottom: 1rem;">
                Showing {len(filtered)} matching tasks:
            </div>
            """
        )

        if not filtered:
            render_html(
                """
                <div class="glass-panel" style="text-align: center; padding: 2rem;">
                    <p style="color: #AAAAAA; margin: 0;">No tasks match your selected criteria.</p>
                </div>
                """
            )
        else:
            cols = st.columns(2)
            for i, t in enumerate(filtered):
                tid = t.get("id", "")
                with cols[i % 2]:
                    render_task_card(
                        t,
                        api_client=api_client,
                        show_actions=True,
                        selectable=select_mode,
                        is_selected=(tid in selected_ids),
                        checkbox_key=f"tb_chk_{tid}",
                        on_select_toggle=toggle_select,
                    )
