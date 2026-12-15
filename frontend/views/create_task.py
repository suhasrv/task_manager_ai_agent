import streamlit as st
from datetime import date
from frontend.components.badges import priority_badge, status_pill, tag_chip, mono_id_pill
from frontend.components.icons import render_page_header, section_heading, svg_icon, render_html


def render_create_task_view(api_client) -> None:
    """
    Render structured task creation form with live design-token preview.
    """
    render_page_header(
        title="Create New Task",
        subtitle="Add a structured work item with priority weighting, deadlines, and taxonomy tags.",
        icon_name="add_task",
        variant="teal",
        eyebrow="Task Builder",
    )

    priority_options = ["low", "medium", "high", "urgent"]
    default_priority = st.session_state.get("def_priority", "medium")
    default_p_idx = (
        priority_options.index(default_priority)
        if default_priority in priority_options
        else 1
    )
    default_hours = float(st.session_state.get("def_hours", 2.0))

    col_form, col_preview = st.columns([1.3, 1])

    with col_form:
        st.markdown("<div class='glass-panel'>", unsafe_allow_html=True)
        with st.form("create_task_form", clear_on_submit=True):
            title = st.text_input(
                "Task Title *",
                placeholder="e.g. Implement OAuth2 login with Google",
            )
            description = st.text_area(
                "Description",
                placeholder="Detailed steps, constraints, and acceptance criteria...",
                height=120,
            )

            c1, c2 = st.columns(2)
            with c1:
                priority = st.selectbox(
                    "Priority Level",
                    priority_options,
                    index=default_p_idx,
                )
            with c2:
                due_date_val = st.date_input("Target Due Date", value=date.today())

            c3, c4 = st.columns(2)
            with c3:
                estimated_hours = st.number_input(
                    "Estimated Hours",
                    min_value=0.5,
                    max_value=120.0,
                    value=default_hours,
                    step=0.5,
                )
            with c4:
                tags_input = st.text_input(
                    "Tags (comma separated)",
                    placeholder="frontend, auth, security",
                )

            submitted = st.form_submit_button(
                "Create Task",
                icon=":material/rocket_launch:",
                use_container_width=True,
                type="primary",
            )

            if submitted:
                if not title.strip():
                    st.error("Task title is required.", icon=":material/error:")
                else:
                    parsed_tags = [
                        t.strip() for t in tags_input.split(",") if t.strip()
                    ]
                    due_iso = due_date_val.isoformat() if due_date_val else None

                    payload = {
                        "title": title.strip(),
                        "description": description.strip(),
                        "priority": priority,
                        "status": "pending",
                        "due_date": due_iso,
                        "estimated_hours": float(estimated_hours),
                        "tags": parsed_tags,
                    }

                    try:
                        res = api_client.create_task(payload)
                        st.success(
                            f"Task '{title}' created successfully.",
                            icon=":material/check_circle:",
                        )
                        st.toast(
                            f"Task created with ID {res.get('id', '')[:8]}",
                            icon=":material/task_alt:",
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(
                            f"Failed to create task: {e}",
                            icon=":material/error:",
                        )

        st.markdown("</div>", unsafe_allow_html=True)

    with col_preview:
        st.markdown(
            section_heading("Design Token Preview", "visibility", color="#8DD017"),
            unsafe_allow_html=True,
        )

        cal_icon = svg_icon("calendar_month", size=14, color="#AAAAAA")
        timer_icon = svg_icon("timer", size=14, color="#AAAAAA")
        tip_icon = svg_icon("lightbulb", size=16, color="#8DD017")

        render_html(
            f"""
            <div class="task-item-card">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.45rem;">
                    <div style="display:flex; flex-wrap:wrap; gap:0.35rem;">
                        {priority_badge('urgent')}
                        {status_pill('pending')}
                    </div>
                    {mono_id_pill('preview01')}
                </div>
                <div style="font-size: 1.05rem; font-weight: 700; color: #FFFFFF; margin-top: 0.35rem; margin-bottom: 0.35rem;">
                    Example Preview Card
                </div>
                <div style="font-size: 0.85rem; color: #AAAAAA; margin-bottom: 0.65rem; line-height: 1.45;">
                    This card reflects the frosted glass surfaces, shapes, and vector badges applied across all workspace views.
                </div>
                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; color: #AAAAAA;">
                    <span style="display:inline-flex;align-items:center;gap:0.3rem;">{cal_icon}<span>Due: {date.today().strftime('%b %d, %Y')}</span></span>
                    <span style="display:inline-flex;align-items:center;gap:0.25rem;">{timer_icon}<span>2.5h</span></span>
                </div>
                <div style="display:flex; flex-wrap:wrap; margin-top: 0.15rem;">
                    {tag_chip('preview')}
                    {tag_chip('nvidia-glass')}
                </div>
            </div>
            """
        )

        render_html(
            f"""
            <div class="glass-panel" style="margin-top: 1rem; font-size: 0.85rem; color: #AAAAAA;">
                <div style="color: #8DD017; font-weight: 700; margin-bottom: 0.3rem; display:inline-flex; align-items:center; gap:0.4rem;">
                    {tip_icon}<span>Vector Indexing</span>
                </div>
                <div>
                    Tasks created here are automatically vectorized into ChromaDB, making them instantly searchable via semantic natural language queries.
                </div>
            </div>
            """
        )
