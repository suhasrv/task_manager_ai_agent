import html
import streamlit as st
from frontend.components.cards import render_task_card
from frontend.components.icons import render_page_header, icon_squircle, render_html


def render_search_view(api_client) -> None:
    """
    Render semantic natural language vector search powered by ChromaDB embeddings.
    """
    render_page_header(
        title="Semantic Task Search",
        subtitle="Search across task descriptions, titles, and context using ChromaDB vector embeddings.",
        icon_name="search",
        variant="sky",
        eyebrow="Vector Retrieval",
    )

    query = st.text_input(
        "Semantic Search Query",
        placeholder="e.g. 'high priority security issues' or 'frontend user interface bugs'",
        label_visibility="collapsed",
    )

    st.markdown(
        "<p style='font-size: 0.85rem; color: #AAAAAA; font-weight: 600; margin-bottom: 0.4rem;'>Suggested Searches:</p>",
        unsafe_allow_html=True,
    )
    s1, s2, s3, s4 = st.columns(4)
    quick_q = None
    with s1:
        if st.button(
            "Authentication & Security",
            icon=":material/security:",
            use_container_width=True,
        ):
            quick_q = "authentication security login"
    with s2:
        if st.button(
            "Frontend & UI Styling",
            icon=":material/palette:",
            use_container_width=True,
        ):
            quick_q = "frontend ui styling redesign"
    with s3:
        if st.button(
            "Database & Storage",
            icon=":material/database:",
            use_container_width=True,
        ):
            quick_q = "database storage migration sql"
    with s4:
        if st.button(
            "High Priority Urgencies",
            icon=":material/bolt:",
            use_container_width=True,
        ):
            quick_q = "urgent high priority deadline"

    active_query = quick_q or query

    st.markdown("<div style='height: 0.85rem;'></div>", unsafe_allow_html=True)

    if active_query:
        with st.spinner("Searching vector index..."):
            res = api_client.search_tasks(active_query)

        # Prefer hydrated tasks returned in a single batch by /api/v1/search;
        # fallback gracefully to per-ID lookups only if backend omits "tasks".
        if "tasks" in res and isinstance(res["tasks"], list):
            matched_tasks = [t for t in res["tasks"] if t]
        else:
            results_data = res.get("results", {})
            ids_nested = results_data.get("ids", [[]])
            matched_ids = ids_nested[0] if ids_nested else []
            matched_tasks = [
                t for tid in matched_ids if (t := api_client.get_task(tid))
            ]

        safe_query = html.escape(active_query)
        render_html(
            f"""
            <div style="font-weight: 600; color: #8DD017; font-size: 0.95rem; margin-bottom: 1rem;">
                Found {len(matched_tasks)} semantic matches for: <em>&ldquo;{safe_query}&rdquo;</em>
            </div>
            """
        )

        if not matched_tasks:
            render_html(
                """
                <div class="glass-panel" style="text-align: center; padding: 2rem;">
                    <p style="color: #AAAAAA; margin: 0;">No active matching tasks found in vector space.</p>
                </div>
                """
            )
        else:
            cols = st.columns(2)
            for idx, task in enumerate(matched_tasks):
                with cols[idx % 2]:
                    render_task_card(task, api_client=api_client, show_actions=True)
    else:
        render_html(
            f"""
            <div class="glass-panel" style="text-align: center; padding: 3rem 1rem;">
                <div style="margin-bottom: 0.75rem;">{icon_squircle("neurology", variant="green", size=28, box_cls="hero-badge")}</div>
                <div class="hero-title" style="font-size: 1.5rem !important;">Semantic Natural Language Search</div>
                <p style="color: #AAAAAA; font-size: 0.9rem; margin-top: 0.45rem; max-width: 520px; margin-left: auto; margin-right: auto;">
                    ChromaDB matches your queries by conceptual similarity rather than simple keyword matching. Try asking for concepts like &ldquo;cloud infrastructure&rdquo; or &ldquo;performance bugs&rdquo;.
                </p>
            </div>
            """
        )
