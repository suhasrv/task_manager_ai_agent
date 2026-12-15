import streamlit as st
from typing import List, Dict, Any
from datetime import datetime, date
from frontend.components.cards import render_task_card
from frontend.components.batch_actions import render_batch_action_bar, get_selection_state
from frontend.components.icons import render_page_header, icon_squircle, svg_icon, shape_badge, render_html


def render_schedule_view(api_client, tasks: List[Dict[str, Any]]) -> None:
    """
    Render calendar & deadlines view with overdue alert cards,
    today's itinerary, upcoming days timeline, and batch deletion operations.
    """
    render_page_header(
        title="Schedule & Deadlines",
        subtitle="Timeline intelligence, overdue item alerts, and chronological task planning.",
        icon_name="calendar_month",
        variant="sky",
        eyebrow="Temporal Planning",
    )

    select_mode = render_batch_action_bar(tasks, api_client, view_prefix="sch")
    selected_ids = get_selection_state("sch")

    def toggle_select(tid: str, is_checked: bool):
        if is_checked:
            selected_ids.add(tid)
        else:
            selected_ids.discard(tid)

    today = date.today()

    overdue = []
    due_today = []
    due_upcoming = []
    unscheduled = []

    for t in tasks:
        due = t.get("due_date")
        status = t.get("status")
        if not due:
            unscheduled.append(t)
            continue
        try:
            d_str = str(due)[:10]
            d_obj = datetime.strptime(d_str, "%Y-%m-%d").date()
            if status != "completed" and d_obj < today:
                overdue.append(t)
            elif d_obj == today:
                due_today.append(t)
            elif d_obj > today:
                due_upcoming.append((d_obj, t))
            else:
                unscheduled.append(t)
        except Exception:
            unscheduled.append(t)

    # 1. OVERDUE ALERT BANNER
    if overdue:
        render_html(
            f"""
            <div class="stat-card urgent" style="margin-bottom: 1.5rem;">
                <div style="display: flex; align-items: center; justify-content: space-between; gap: 1rem;">
                    <div style="display: flex; align-items: center; gap: 0.85rem;">
                        {icon_squircle("warning", variant="rose", size=20)}
                        <div>
                            <div style="font-size: 1.1rem; font-weight: 800; color: #FFFFFF;">
                                Overdue Deadlines ({len(overdue)})
                            </div>
                            <p style="color: #FDA4AF; font-size: 0.85rem; margin: 0.2rem 0 0 0;">
                                These tasks have passed their target completion date and require immediate intervention.
                            </p>
                        </div>
                    </div>
                    <span class="mono-id" style="color: #FB7185; border-color: rgba(251, 113, 133, 0.45); font-size: 0.85rem;">
                        {shape_badge("diamond", "#FB7185", 9)}<span>ACTION REQUIRED</span>
                    </span>
                </div>
            </div>
            """
        )

        cols = st.columns(2)
        for i, t in enumerate(overdue):
            tid = t.get("id", "")
            with cols[i % 2]:
                render_task_card(
                    t,
                    api_client=api_client,
                    show_actions=True,
                    selectable=select_mode,
                    is_selected=(tid in selected_ids),
                    checkbox_key=f"sch_ovd_{tid}",
                    on_select_toggle=toggle_select,
                )

        st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)

    # 2. DUE TODAY
    today_icon = svg_icon("today", size=18, color="#8DD017")
    render_html(
        f"""
        <div style="border-bottom: 2px solid #76B900; padding-bottom: 0.5rem; margin-bottom: 1rem; display: flex; justify-content: space-between; align-items: center;">
            <span style="font-weight: 700; color: #FFFFFF; font-size: 1.12rem; display:inline-flex; align-items:center; gap:0.5rem;">
                {today_icon}<span>Scheduled for Today</span>
            </span>
            <span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12);">Today: {today.strftime("%b %d, %Y")}</span>
        </div>
        """
    )

    if due_today:
        cols = st.columns(2)
        for i, t in enumerate(due_today):
            tid = t.get("id", "")
            with cols[i % 2]:
                render_task_card(
                    t,
                    api_client=api_client,
                    show_actions=True,
                    selectable=select_mode,
                    is_selected=(tid in selected_ids),
                    checkbox_key=f"sch_tdy_{tid}",
                    on_select_toggle=toggle_select,
                )
    else:
        render_html(
            """
            <div class="glass-panel" style="padding: 1.25rem; margin-bottom: 1.5rem; text-align: center;">
                <p style="color: #AAAAAA; margin: 0;">No tasks currently scheduled for today.</p>
            </div>
            """
        )

    st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)

    # 3. UPCOMING TIMELINE
    upcoming_icon = svg_icon("event_upcoming", size=18, color="#AAAAAA")
    render_html(
        f"""
        <div style="border-bottom: 1px solid rgba(255, 255, 255, 0.16); padding-bottom: 0.5rem; margin-bottom: 1rem;">
            <span style="font-weight: 700; color: #FFFFFF; font-size: 1.12rem; display:inline-flex; align-items:center; gap:0.5rem;">
                {upcoming_icon}<span>Upcoming Days</span>
            </span>
        </div>
        """
    )

    if due_upcoming:
        due_upcoming.sort(key=lambda x: x[0])
        cols = st.columns(2)
        for i, (d_obj, t) in enumerate(due_upcoming):
            tid = t.get("id", "")
            delta = (d_obj - today).days
            rel_str = f"in {delta} days" if delta > 1 else "Tomorrow"
            with cols[i % 2]:
                st.caption(f":material/schedule: {d_obj.strftime('%A, %b %d')} ({rel_str})")
                render_task_card(
                    t,
                    api_client=api_client,
                    show_actions=True,
                    selectable=select_mode,
                    is_selected=(tid in selected_ids),
                    checkbox_key=f"sch_upc_{tid}",
                    on_select_toggle=toggle_select,
                )
    else:
        render_html(
            """
            <div class="glass-panel" style="padding: 1.25rem; margin-bottom: 1.5rem; text-align: center;">
                <p style="color: #AAAAAA; margin: 0;">No upcoming scheduled tasks on the calendar.</p>
            </div>
            """
        )

    # 4. UNSCHEDULED / BACKLOG
    with st.expander(f"Unscheduled Tasks & Archive ({len(unscheduled)})", icon=":material/inventory_2:"):
        if unscheduled:
            cols = st.columns(2)
            for i, t in enumerate(unscheduled):
                tid = t.get("id", "")
                with cols[i % 2]:
                    render_task_card(
                        t,
                        api_client=api_client,
                        show_actions=True,
                        selectable=select_mode,
                        is_selected=(tid in selected_ids),
                        checkbox_key=f"sch_uns_{tid}",
                        on_select_toggle=toggle_select,
                    )
        else:
            st.write("All tasks have scheduled target dates.")
