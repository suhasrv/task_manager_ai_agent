import streamlit as st
from typing import List, Dict, Any, Set
from frontend.components.icons import svg_icon, shape_badge, render_html


def get_selection_state(view_prefix: str) -> Set[str]:
    """Retrieve or initialize the set of selected task IDs for a given view."""
    key = f"{view_prefix}_selected_task_ids"
    if key not in st.session_state:
        st.session_state[key] = set()
    return st.session_state[key]


def render_batch_action_bar(
    tasks: List[Dict[str, Any]],
    api_client,
    view_prefix: str = "tb",
) -> bool:
    """
    Render SaaS batch operations bar with Select All, Delete Selected,
    and Delete All capabilities with multi-stage confirmation dialogs.
    Returns whether multi-select mode is active.
    """
    total_count = len(tasks)
    if total_count == 0:
        return False

    prefix = view_prefix
    mode_key = f"{prefix}_select_mode"
    confirm_del_all_key = f"{prefix}_confirm_del_all"
    confirm_del_sel_key = f"{prefix}_confirm_del_sel"

    selected_ids = get_selection_state(view_prefix)
    current_task_ids = {t.get("id") for t in tasks if t.get("id")}
    selected_ids.intersection_update(current_task_ids)

    st.markdown(
        '<div class="glass-panel" style="padding: 0.85rem 1.25rem; margin-bottom: 1.25rem;">',
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.35, 2.65], gap="small", vertical_alignment="center")

    with col_left:
        is_select_mode = st.toggle(
            ":material/checklist: Multi-Select Mode",
            key=mode_key,
            value=st.session_state.get(mode_key, False),
        )
        if is_select_mode:
            sel_count = len(selected_ids)
            sel_shape = shape_badge("diamond", "#8DD017", size=9)
            st.markdown(
                f'<span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); background: rgba(118, 185, 0, 0.12);">'
                f"{sel_shape}<span>{sel_count} of {total_count} Selected</span></span>",
                unsafe_allow_html=True,
            )

    with col_right:
        with st.container(key=f"{prefix}_batch_btns"):
            if is_select_mode:
                c1, c2, c3, c4 = st.columns([0.9, 1.0, 1.4, 1.4], gap="small")
                with c1:
                    if st.button(
                        "All",
                        key=f"{prefix}_btn_sel_all",
                        icon=":material/done_all:",
                        help="Select all displayed tasks",
                        use_container_width=True,
                    ):
                        selected_ids.update(current_task_ids)
                        st.rerun()
                with c2:
                    if st.button(
                        "Clear",
                        key=f"{prefix}_btn_clear",
                        icon=":material/deselect:",
                        help="Clear current selection",
                        use_container_width=True,
                    ):
                        selected_ids.clear()
                        st.rerun()
                with c3:
                    sel_count = len(selected_ids)
                    btn_label = f"Delete ({sel_count})"
                    if st.button(
                        btn_label,
                        key=f"{prefix}_btn_del_sel",
                        icon=":material/delete:",
                        disabled=(sel_count == 0),
                        use_container_width=True,
                    ):
                        st.session_state[confirm_del_sel_key] = True
                        st.session_state[confirm_del_all_key] = False
                        st.rerun()
                with c4:
                    if st.button(
                        "Delete All",
                        key=f"{prefix}_btn_del_all_mode",
                        icon=":material/delete_sweep:",
                        use_container_width=True,
                    ):
                        st.session_state[confirm_del_all_key] = True
                        st.session_state[confirm_del_sel_key] = False
                        st.rerun()
            else:
                _, c_del_all = st.columns([1.0, 2.4], gap="small")
                with c_del_all:
                    if st.button(
                        f"Delete All Tasks ({total_count})",
                        key=f"{prefix}_btn_del_all_direct",
                        icon=":material/delete_sweep:",
                        use_container_width=True,
                    ):
                        st.session_state[confirm_del_all_key] = True
                        st.session_state[confirm_del_sel_key] = False
                        st.rerun()

    warn_icon = svg_icon("warning", size=20, color="#FB7185")

    if st.session_state.get(confirm_del_sel_key, False):
        sel_count = len(selected_ids)
        render_html(
            f"""
            <div class="stat-card urgent" style="margin-top: 0.75rem; border: 1px solid rgba(251, 113, 133, 0.55);">
                <div style="font-weight: 700; color: #FFFFFF; font-size: 1rem; display:flex; align-items:center; gap:0.5rem;">
                    {warn_icon}<span>Confirm Batch Deletion of {sel_count} Selected Tasks</span>
                </div>
                <div style="color: #FDA4AF; font-size: 0.85rem; margin-top: 0.25rem;">
                    This will permanently delete {sel_count} tasks from your workspace. This action cannot be undone.
                </div>
            </div>
            """
        )
        with st.container(key=f"{prefix}_batch_confirm_sel"):
            conf_col1, conf_col2 = st.columns([1.3, 1.0], gap="small")
            with conf_col1:
                if st.button(
                    f"Confirm Delete ({sel_count})",
                    key=f"{prefix}_confirm_sel_yes",
                    type="primary",
                    icon=":material/delete:",
                    use_container_width=True,
                ):
                    with st.spinner("Deleting selected tasks..."):
                        deleted = api_client.delete_tasks(list(selected_ids))
                        st.session_state[confirm_del_sel_key] = False
                        selected_ids.clear()
                        st.toast(
                            f"Successfully deleted {deleted} tasks.",
                            icon=":material/check_circle:",
                        )
                        st.rerun()
            with conf_col2:
                if st.button(
                    "Cancel",
                    key=f"{prefix}_confirm_sel_no",
                    icon=":material/close:",
                    use_container_width=True,
                ):
                    st.session_state[confirm_del_sel_key] = False
                    st.rerun()

    if st.session_state.get(confirm_del_all_key, False):
        render_html(
            f"""
            <div class="stat-card urgent" style="margin-top: 0.75rem; border: 1px solid rgba(251, 113, 133, 0.7);">
                <div style="font-weight: 800; color: #FFFFFF; font-size: 1.05rem; display:flex; align-items:center; gap:0.5rem;">
                    {warn_icon}<span>DANGER ZONE: Confirm Deletion of ALL {total_count} Tasks</span>
                </div>
                <div style="color: #FDA4AF; font-size: 0.85rem; margin-top: 0.25rem;">
                    You are about to permanently delete <strong>EVERY task ({total_count} items)</strong> in your workspace.
                    This operation is IRREVERSIBLE.
                </div>
            </div>
            """
        )
        with st.container(key=f"{prefix}_batch_confirm_all"):
            conf_col1, conf_col2 = st.columns([1.4, 1.0], gap="small")
            with conf_col1:
                if st.button(
                    "Confirm Delete All Tasks",
                    key=f"{prefix}_confirm_all_yes",
                    type="primary",
                    icon=":material/delete_sweep:",
                    use_container_width=True,
                ):
                    with st.spinner("Deleting all tasks..."):
                        all_ids = list(current_task_ids)
                        deleted = api_client.delete_tasks(all_ids)
                        st.session_state[confirm_del_all_key] = False
                        selected_ids.clear()
                        st.toast(
                            f"Successfully deleted all {deleted} tasks.",
                            icon=":material/check_circle:",
                        )
                        st.rerun()
            with conf_col2:
                if st.button(
                    "Cancel",
                    key=f"{prefix}_confirm_all_no",
                    icon=":material/close:",
                    use_container_width=True,
                ):
                    st.session_state[confirm_del_all_key] = False
                    st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)
    return is_select_mode
