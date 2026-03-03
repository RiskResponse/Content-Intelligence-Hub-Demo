"""
Content Intelligence Hub - Streamlit Application

Content-first dashboard for marketing teams:
1. Dashboard - Stats, top performers, filterable content list
2. Search - Natural language discovery with AI answers
3. Content Detail - View content + inline repurpose
"""

import streamlit as st
from datetime import datetime
import traceback

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import config
from src.db import get_pool
from src.agents.query_agent import create_query_agent, discover_content
from src.agents.repurpose_agent import create_repurpose_agent, repurpose_content
from src import search
from src.auth import create_authenticator, login_page, logout_button, get_current_user

# Page configuration
st.set_page_config(
    page_title="Content Intelligence Hub",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Reduce visual weight of tertiary card buttons
st.markdown("""
<style>
    button[kind="tertiary"] {
        font-size: 0.75em;
        opacity: 0.5;
        padding: 2px 0;
    }
    button[kind="tertiary"]:hover {
        opacity: 1;
    }
</style>
""", unsafe_allow_html=True)

# ── Content type color map ────────────────────────────────────────────────
TYPE_COLORS = {
    "blog": "#3b82f6",
    "case_study": "#10b981",
    "email": "#f59e0b",
    "social_post": "#8b5cf6",
    "landing_page": "#ef4444",
    "whitepaper": "#06b6d4",
}


def _type_color(content_type: str) -> str:
    """Return CSS color for a content type."""
    return TYPE_COLORS.get(content_type, "#6b7280")


# ── Session state ─────────────────────────────────────────────────────────
def init_session_state():
    """Initialize session state variables."""
    defaults = {
        "current_view": "dashboard",
        "detail_content_id": None,
        "back_to": "dashboard",
        "search_query": "",
        "search_results": None,
        "db_conn": None,
        "query_agent": None,
        "repurpose_agent": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def navigate_to(view: str, **kwargs):
    """Navigate to a view, setting any extra session state."""
    st.session_state.current_view = view
    for k, v in kwargs.items():
        st.session_state[k] = v


# ── Cached resources ──────────────────────────────────────────────────────
@st.cache_resource
def get_db_connection():
    try:
        config.validate_config()
        return get_pool()
    except Exception as e:
        st.error(f"Failed to connect to database: {e}")
        return None


@st.cache_resource
def get_query_agent(_conn):
    try:
        return create_query_agent(_conn)
    except Exception as e:
        st.error(f"Failed to initialize Query Agent: {e}")
        return None


@st.cache_resource
def get_repurpose_agent(_conn):
    try:
        return create_repurpose_agent(_conn)
    except Exception as e:
        st.error(f"Failed to initialize Repurpose Agent: {e}")
        return None


# ── Card component ────────────────────────────────────────────────────────
def render_content_card(item: dict, key_prefix: str = "card"):
    """
    Render a clickable content card.
    Clicking navigates to the Content Detail view.
    """
    content_type = item.get("content_type", "unknown")
    color = _type_color(content_type)
    score = item.get("performance_score", 0)
    score_color = "#10b981" if score and score >= 80 else "#9ca3af"

    card_html = f"""
    <div style="
        border: 1px solid #374151;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 0px;
        display: flex;
        gap: 16px;
        align-items: flex-start;
        cursor: pointer;
    ">
        <div style="
            background: {color}22;
            color: {color};
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 0.8em;
            font-weight: 600;
            white-space: nowrap;
            min-width: 80px;
            text-align: center;
        ">{content_type}</div>
        <div style="flex: 1;">
            <div style="font-weight: 600; font-size: 1.05em; margin-bottom: 4px;">
                {item.get('title', 'Untitled')}
            </div>
            <div style="color: #9ca3af; font-size: 0.85em;">
                {item.get('persona', '')} &middot;
                {item.get('funnel_stage', '')} &middot;
                <span style="color: {score_color};">{score}/100</span>
            </div>
        </div>
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)

    # Hidden-label button for click handling (Streamlit requires a widget for interaction)
    if st.button(
        "Open",
        key=f"{key_prefix}_{item['uuid']}",
        use_container_width=True,
        type="tertiary",
    ):
        navigate_to(
            "detail",
            detail_content_id=item["uuid"],
            back_to=st.session_state.current_view,
        )
        st.rerun()


# ── Dashboard view ────────────────────────────────────────────────────────
def dashboard_view(conn, query_agent):
    """Dashboard: stats, top performers, filterable content list."""

    # Search bar
    query = st.text_input(
        "Search",
        placeholder="Search your content library...",
        label_visibility="collapsed",
        key="dash_search",
    )
    if query:
        navigate_to("search", search_query=query)
        st.rerun()

    # Stats row
    stats = search.get_content_stats(conn)
    avg_perf = search.get_avg_performance(conn)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Content", stats["total"])
    c2.metric("Content Types", len(stats["by_content_type"]))
    c3.metric("Personas", len(stats["by_persona"]))
    c4.metric("Avg Performance", f"{avg_perf:.0f}/100")

    # Top performers + distribution
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("#### Top Performers")
        top = search.get_top_performers(conn, limit=5)
        for item in top:
            render_content_card(item, key_prefix="top")

    with col_right:
        st.markdown("#### By Content Type")
        for ct, count in sorted(stats["by_content_type"].items()):
            color = _type_color(ct)
            st.markdown(
                f'<span style="color:{color}; font-weight:600;">{ct}</span>: {count}',
                unsafe_allow_html=True,
            )

        st.markdown("#### By Persona")
        for persona, count in sorted(stats["by_persona"].items()):
            st.markdown(f"{persona}: {count}")

    st.markdown("---")

    # Filterable content list
    st.markdown("#### All Content")

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        filter_type = st.selectbox(
            "Content Type",
            ["All"] + list(stats["by_content_type"].keys()),
        )
    with fc2:
        filter_persona = st.selectbox(
            "Persona",
            ["All"] + list(stats["by_persona"].keys()),
        )
    with fc3:
        filter_stage = st.selectbox(
            "Funnel Stage",
            ["All", "awareness", "consideration", "decision", "retention"],
        )

    filters = {}
    if filter_type != "All":
        filters["content_type"] = filter_type
    if filter_persona != "All":
        filters["persona"] = filter_persona
    if filter_stage != "All":
        filters["funnel_stage"] = filter_stage

    result = search.list_all_content(conn, limit=50, filters=filters or None)
    items = result["items"]

    if items:
        st.caption(f"Showing {len(items)} of {result['total']} items")
        for item in items:
            render_content_card(item, key_prefix="all")
    else:
        st.info("No content found with selected filters.")


# ── Search view ───────────────────────────────────────────────────────────
def search_view(conn, query_agent):
    """Search: natural language discovery with AI answers."""

    # Search bar
    query = st.text_input(
        "Search",
        value=st.session_state.get("search_query", ""),
        placeholder="Ask a question about your content...",
        label_visibility="collapsed",
        key="search_input",
    )

    col1, col2 = st.columns([1, 5])
    with col1:
        search_clicked = st.button("Search", type="primary")
    with col2:
        if st.button("Clear"):
            st.session_state.search_results = None
            st.session_state.search_query = ""
            st.rerun()

    # Execute search
    if search_clicked and query:
        st.session_state.search_query = query
        with st.spinner("Searching..."):
            try:
                result = discover_content(query_agent, query)
                st.session_state.search_results = result
            except Exception as e:
                st.error(f"Search failed: {e}")
                st.code(traceback.format_exc())

    # Display results
    results = st.session_state.get("search_results")
    if results:
        # AI answer
        st.markdown("#### Answer")
        st.info(results.get("answer", "No answer available"))

        # Result cards
        items = results.get("results", [])
        if items:
            st.markdown(f"#### {len(items)} results")
            for item in items:
                render_content_card(item, key_prefix="search")
        else:
            st.warning("No results found. Try a different query.")

        # Debug metadata
        if results.get("metadata"):
            with st.expander("Query metadata"):
                st.json(results["metadata"])


# ── Content Detail view ───────────────────────────────────────────────────
def detail_view(conn, repurpose_agent):
    """Content Detail: full content view with inline repurpose."""
    content_id = st.session_state.get("detail_content_id")
    back_to = st.session_state.get("back_to", "dashboard")

    if not content_id:
        navigate_to("dashboard")
        st.rerun()
        return

    # Back button
    back_label = "Back to Dashboard" if back_to == "dashboard" else "Back to Search"
    if st.button(f"< {back_label}"):
        navigate_to(back_to)
        st.rerun()

    # Fetch content
    item = search.get_content_by_id(conn, content_id)
    if not item:
        st.error("Content not found.")
        return

    # Two-column layout
    left, right = st.columns([3, 2])

    # Left: content details
    with left:
        st.markdown(f"## {item['title']}")

        # Metadata line
        ct = item.get("content_type", "")
        color = _type_color(ct)
        score = item.get("performance_score", 0)
        score_color = "#10b981" if score and score >= 80 else "#9ca3af"
        st.markdown(
            f'<span style="color:{color}; font-weight:600;">{ct}</span> &middot; '
            f'{item.get("persona", "")} &middot; '
            f'{item.get("funnel_stage", "")} &middot; '
            f'<span style="color:{score_color};">{score}/100</span>',
            unsafe_allow_html=True,
        )

        # Topics
        topics = item.get("topics", [])
        if topics and isinstance(topics, list):
            st.markdown(f"**Topics:** {', '.join(topics)}")

        # URL
        if item.get("url"):
            st.markdown(f"[Source link]({item['url']})")

        st.markdown("---")

        # Summary
        if item.get("summary"):
            st.markdown("#### Summary")
            st.markdown(item["summary"])

        # Body
        st.markdown("#### Full Content")
        st.markdown(item.get("body", "No content available."))

        st.markdown("---")

        # Similar content
        st.markdown("#### Similar Content")
        similar = search.get_similar_content(conn, content_id, limit=3)
        if similar:
            for s in similar:
                render_content_card(s, key_prefix="similar")
        else:
            st.caption("No similar content found.")

    # Right: repurpose panel
    with right:
        st.markdown("#### Repurpose")

        # Format checkboxes
        fc1, fc2 = st.columns(2)
        with fc1:
            linkedin = st.checkbox("LinkedIn Post", value=True)
            twitter = st.checkbox("Twitter Thread")
        with fc2:
            email_fmt = st.checkbox("Email")
            summary_fmt = st.checkbox("Summary")

        selected_formats = []
        if linkedin:
            selected_formats.append("linkedin")
        if email_fmt:
            selected_formats.append("email")
        if twitter:
            selected_formats.append("twitter")
        if summary_fmt:
            selected_formats.append("summary")

        # Tone selector
        tone = st.selectbox(
            "Tone",
            ["professional", "casual", "technical", "friendly"],
        )

        # Advanced settings
        custom_instructions = {}
        with st.expander("Advanced settings"):
            general = st.text_area(
                "Instructions (all formats)",
                placeholder="e.g., Focus on ROI metrics",
                height=80,
            )

            for fmt in selected_formats:
                specific = st.text_area(
                    f"{fmt.capitalize()}-specific",
                    placeholder=f"Instructions for {fmt} only",
                    height=60,
                    key=f"inst_{fmt}",
                )
                combined = general
                if specific:
                    combined = f"{combined}\n{specific}" if combined else specific
                custom_instructions[fmt] = combined

        # Generate button
        generate = st.button(
            "Generate",
            type="primary",
            disabled=not selected_formats,
            use_container_width=True,
        )

        if generate and repurpose_agent:
            with st.spinner("Generating content..."):
                try:
                    result = repurpose_content(
                        repurpose_agent,
                        content_id,
                        selected_formats,
                        tone,
                        custom_instructions,
                    )

                    if result["success"]:
                        st.success(f"Generated {len(result['generated'])} formats")

                        tabs = st.tabs(
                            [f.upper() for f in selected_formats]
                        )
                        for idx, fmt in enumerate(selected_formats):
                            with tabs[idx]:
                                if fmt in result["generated"]:
                                    content = result["generated"][fmt]
                                    quality = result["quality_scores"].get(fmt, 0)

                                    if quality >= 0.8:
                                        st.caption(f"Quality: {quality:.2f}")
                                    elif quality >= 0.6:
                                        st.caption(f"Quality: {quality:.2f} (needs review)")
                                    else:
                                        st.caption(f"Quality: {quality:.2f} (low)")

                                    st.text_area(
                                        f"{fmt} content",
                                        content,
                                        height=300,
                                        key=f"gen_{fmt}",
                                        label_visibility="collapsed",
                                    )

                                    st.download_button(
                                        "Download",
                                        content,
                                        file_name=f"{fmt}_{item['title'][:30]}.txt",
                                        key=f"dl_{fmt}",
                                    )
                                else:
                                    st.error(f"Failed to generate {fmt}")

                        if result.get("analysis"):
                            with st.expander("Content analysis"):
                                st.json(result["analysis"])
                    else:
                        st.error("Generation failed")
                        for err in result.get("errors", []):
                            st.error(err)

                except Exception as e:
                    st.error(f"Generation failed: {e}")
                    st.code(traceback.format_exc())


# ── Sidebar ───────────────────────────────────────────────────────────────
def render_sidebar(authenticator, conn):
    """Render the minimal sidebar."""
    with st.sidebar:
        st.title("Content Intelligence Hub")

        current_user = get_current_user()
        if current_user:
            st.markdown(f"**{current_user['name']}**")
            st.caption(f"Role: {current_user['role']}")
            logout_button(authenticator, location="sidebar")

        st.markdown("---")

        views = {"Dashboard": "dashboard", "Search": "search"}
        labels = list(views.keys())
        current = st.session_state.current_view
        # Map current_view back to index (default 0 if on detail view)
        idx = 0
        for i, v in enumerate(views.values()):
            if v == current:
                idx = i

        selected = st.radio(
            "Navigation", labels, index=idx, label_visibility="collapsed"
        )
        target = views[selected]
        if target != st.session_state.current_view and st.session_state.current_view != "detail":
            navigate_to(target)
            st.rerun()

        st.markdown("---")

        with st.expander("System"):
            if conn:
                st.markdown("Database: connected")
                try:
                    from scripts.schema import get_collection_info
                    info = get_collection_info(conn)
                    if info["exists"]:
                        st.markdown(f"Content items: {info['count']}")
                except Exception:
                    pass
            st.caption(f"v{config.APP_VERSION}")


# ── Main ──────────────────────────────────────────────────────────────────
def main():
    init_session_state()

    authenticator = st.session_state.get("authenticator") or create_authenticator()
    st.session_state.authenticator = authenticator

    if not st.session_state.get("authentication_status"):
        username, is_authenticated = login_page(authenticator)
        if not is_authenticated:
            st.stop()

    conn = get_db_connection()
    if not conn:
        st.error("Database connection failed")
        st.stop()

    query_agent = get_query_agent(conn)
    repurpose_agent = get_repurpose_agent(conn)

    render_sidebar(authenticator, conn)

    # Route to current view
    view = st.session_state.current_view
    if view == "dashboard":
        dashboard_view(conn, query_agent)
    elif view == "search":
        search_view(conn, query_agent)
    elif view == "detail":
        detail_view(conn, repurpose_agent)
    else:
        navigate_to("dashboard")
        st.rerun()


if __name__ == "__main__":
    main()
