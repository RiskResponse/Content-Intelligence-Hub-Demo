"""
Content Intelligence Hub - Streamlit Application

Multi-page app with:
1. Discovery Page - Query Agent for natural language content search
2. Repurpose Page - LangGraph agent for content format generation
3. Content Library - Browse and filter all content
"""

import streamlit as st
from datetime import datetime
import traceback

# Import our modules (relative imports within src package)
import sys
import os
# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import config
from src.weaviate_client import create_client
from src.agents.query_agent import create_query_agent, discover_content
from src.agents.repurpose_agent import create_repurpose_agent, repurpose_content
from src import search

# Import authentication
from src.auth import create_authenticator, login_page, logout_button, get_current_user

_PAGE_REPURPOSE = "♻️ Repurpose"

# Page configuration
st.set_page_config(
    page_title="Content Intelligence Hub",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Get authenticator instance (not cached due to widget interactions)
def get_authenticator():
    """Get or create authenticator (stored in session state)."""
    if 'authenticator' not in st.session_state:
        st.session_state.authenticator = create_authenticator()
    return st.session_state.authenticator


# Initialize session state
def init_session_state():
    """Initialize session state variables."""
    if 'weaviate_client' not in st.session_state:
        st.session_state.weaviate_client = None
    if 'query_agent' not in st.session_state:
        st.session_state.query_agent = None
    if 'repurpose_agent' not in st.session_state:
        st.session_state.repurpose_agent = None
    if 'conversation_history' not in st.session_state:
        st.session_state.conversation_history = []
    if 'last_search_results' not in st.session_state:
        st.session_state.last_search_results = None
    if 'selected_content_id' not in st.session_state:
        st.session_state.selected_content_id = None


# Connection management
@st.cache_resource
def get_weaviate_client():
    """Get or create Weaviate client (cached)."""
    try:
        config.validate_config()
        client = create_client()
        return client
    except Exception as e:
        st.error(f"Failed to connect to Weaviate: {e}")
        return None


@st.cache_resource
def get_query_agent(_client):
    """Get or create Query Agent (cached)."""
    try:
        return create_query_agent(_client)
    except Exception as e:
        st.error(f"Failed to initialize Query Agent: {e}")
        return None


@st.cache_resource
def get_repurpose_agent(_client):
    """Get or create Repurpose Agent (cached)."""
    try:
        return create_repurpose_agent(_client)
    except Exception as e:
        st.error(f"Failed to initialize Repurpose Agent: {e}")
        return None


# Page: Discovery
def discovery_page(client, agent):
    """Discovery page with Query Agent chat interface."""
    st.title("🔍 Content Discovery")
    st.markdown("Ask questions about your content library in natural language.")
    
    # Example queries
    with st.expander("💡 Example Queries"):
        st.markdown("""
        - "Find our best content about cloud migration for CTOs"
        - "What case studies do we have for the financial services industry?"
        - "Show me high-performing awareness stage content"
        - "Which blog posts mention Kubernetes or containers?"
        - "Find content for developers about DevOps"
        """)
    
    # Query input
    query = st.text_input(
        "What are you looking for?",
        placeholder="e.g., Find content about AI for CFOs",
        key="discovery_query"
    )
    
    col1, col2 = st.columns([1, 5])
    with col1:
        search_button = st.button("🔍 Search", type="primary")
    with col2:
        if st.button("🔄 Clear Results"):
            st.session_state.last_search_results = None
            st.session_state.conversation_history = []
            st.rerun()
    
    # Execute search
    if search_button and query:
        with st.spinner("🤖 Query Agent is searching..."):
            try:
                result = discover_content(agent, query)
                st.session_state.last_search_results = result
                st.session_state.conversation_history.append({
                    "query": query,
                    "result": result,
                    "timestamp": datetime.now()
                })
            except Exception as e:
                st.error(f"Search failed: {e}")
                st.code(traceback.format_exc())
    
    # Display results
    if st.session_state.last_search_results:
        result = st.session_state.last_search_results
        
        # Answer
        st.markdown("### 💬 Answer")
        st.info(result.get('answer', 'No answer available'))
        
        # Results
        results = result.get('results', [])
        if results:
            st.markdown(f"### 📚 Found {len(results)} Results")
            
            for idx, item in enumerate(results):
                with st.expander(f"**{item['title']}**", expanded=(idx == 0)):
                    col1, col2 = st.columns([3, 1])
                    
                    with col1:
                        st.markdown(f"**Summary:** {item['summary']}")
                        st.markdown(f"**Type:** {item['content_type']} | **Persona:** {item['persona']} | **Stage:** {item['funnel_stage']}")
                        if item.get('topics'):
                            topics = item.get('topics', [])
                            if isinstance(topics, list):
                                st.markdown(f"**Topics:** {', '.join(topics)}")
                        st.markdown(f"**Performance:** {item['performance_score']}/100")
                        if item.get('url'):
                            st.markdown(f"**URL:** {item['url']}")
                    
                    with col2:
                        if st.button("♻️ Repurpose This", key=f"repurpose_{item['uuid']}"):
                            st.session_state.selected_content_id = item['uuid']
                            st.session_state.page_nav = _PAGE_REPURPOSE
                            st.rerun()
        else:
            st.warning("No results found. Try refining your query.")
        
        # Show metadata
        if result.get('metadata'):
            with st.expander("🔧 Query Metadata"):
                st.json(result['metadata'])


# Page: Repurpose
def repurpose_page(client, agent):
    """Repurpose page with format selection and generation."""
    st.title("♻️ Content Repurposing")
    st.markdown("Transform existing content into multiple formats with AI.")
    
    # Content selection
    st.markdown("### 1️⃣ Select Source Content")
    
    # Option to use selected content from discovery
    if st.session_state.selected_content_id:
        source_content = search.get_content_by_id(client, st.session_state.selected_content_id)
        if source_content:
            st.success(f"✓ Selected: **{source_content['title']}**")
            content_id = st.session_state.selected_content_id
        else:
            st.warning("Selected content not found.")
            content_id = None
    else:
        # Manual content ID entry or selection
        col1, col2 = st.columns([3, 1])
        with col1:
            content_id = st.text_input(
                "Enter Content ID",
                placeholder="UUID of content to repurpose",
                help="Get the UUID from the Discovery page or Content Library"
            )
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("🔍 Load"):
                if content_id:
                    source_content = search.get_content_by_id(client, content_id)
                    if source_content:
                        st.success(f"✓ Found: **{source_content['title']}**")
                    else:
                        st.error("Content not found")
    
    # Format selection
    st.markdown("### 2️⃣ Choose Output Formats")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        linkedin = st.checkbox("📱 LinkedIn Post", value=True)
    with col2:
        email = st.checkbox("📧 Email", value=True)
    with col3:
        twitter = st.checkbox("🐦 Twitter Thread", value=True)
    with col4:
        summary = st.checkbox("📝 Summary", value=True)
    
    # Collect selected formats
    selected_formats = []
    if linkedin: selected_formats.append("linkedin")
    if email: selected_formats.append("email")
    if twitter: selected_formats.append("twitter")
    if summary: selected_formats.append("summary")
    
    # Customization section
    st.markdown("### 🎨 Customize Generation (Optional)")
    
    with st.expander("⚙️ Advanced Settings"):
        # Tone selector
        tone = st.selectbox(
            "Tone",
            options=["professional", "casual", "technical", "friendly"],
            index=0,
            help="Select the overall tone for generated content"
        )
        
        # General instructions
        general_instructions = st.text_area(
            "General Instructions (applies to all formats)",
            placeholder="e.g., 'Focus on ROI metrics' or 'Use a storytelling approach'",
            height=80,
            help="These instructions will be applied to all selected formats"
        )
        
        # Format-specific instructions
        st.markdown("**Format-Specific Instructions** (optional)")
        
        col1, col2 = st.columns(2)
        with col1:
            if linkedin:
                linkedin_instructions = st.text_area(
                    "LinkedIn-specific",
                    placeholder="e.g., 'Include 5 hashtags' or 'Keep it under 200 words'",
                    height=60,
                    key="linkedin_inst"
                )
            else:
                linkedin_instructions = ""
                
            if twitter:
                twitter_instructions = st.text_area(
                    "Twitter-specific",
                    placeholder="e.g., 'Make it 3 tweets only' or 'Use emojis'",
                    height=60,
                    key="twitter_inst"
                )
            else:
                twitter_instructions = ""
        
        with col2:
            if email:
                email_instructions = st.text_area(
                    "Email-specific",
                    placeholder="e.g., 'Add a PS section' or 'Include pricing'",
                    height=60,
                    key="email_inst"
                )
            else:
                email_instructions = ""
                
            if summary:
                summary_instructions = st.text_area(
                    "Summary-specific",
                    placeholder="e.g., 'Focus on technical details'",
                    height=60,
                    key="summary_inst"
                )
            else:
                summary_instructions = ""
        
        # Combine general and specific instructions
        custom_instructions = {}
        if linkedin:
            combined = general_instructions
            if linkedin_instructions:
                combined = f"{combined}\n{linkedin_instructions}" if combined else linkedin_instructions
            custom_instructions["linkedin"] = combined
        if email:
            combined = general_instructions
            if email_instructions:
                combined = f"{combined}\n{email_instructions}" if combined else email_instructions
            custom_instructions["email"] = combined
        if twitter:
            combined = general_instructions
            if twitter_instructions:
                combined = f"{combined}\n{twitter_instructions}" if combined else twitter_instructions
            custom_instructions["twitter"] = combined
        if summary:
            combined = general_instructions
            if summary_instructions:
                combined = f"{combined}\n{summary_instructions}" if combined else summary_instructions
            custom_instructions["summary"] = combined
    
    # Generate button
    st.markdown("### 3️⃣ Generate Content")
    
    generate_button = st.button(
        "✨ Generate All Formats",
        type="primary",
        disabled=not (content_id and selected_formats)
    )
    
    # Execute repurposing
    if generate_button:
        with st.spinner("🤖 LangGraph Agent is generating content..."):
            try:
                result = repurpose_content(agent, content_id, selected_formats, tone, custom_instructions)
                
                if result['success']:
                    st.success(f"✅ Generated {len(result['generated'])} formats!")
                    
                    # Display generated content in tabs
                    st.markdown("### 📄 Generated Content")
                    
                    tabs = st.tabs([f.upper() for f in selected_formats])
                    
                    for idx, format_type in enumerate(selected_formats):
                        with tabs[idx]:
                            if format_type in result['generated']:
                                content = result['generated'][format_type]
                                quality = result['quality_scores'].get(format_type, 0)
                                
                                # Quality indicator
                                if quality >= 0.8:
                                    st.success(f"Quality Score: {quality:.2f} ✓")
                                elif quality >= 0.6:
                                    st.warning(f"Quality Score: {quality:.2f} ⚠")
                                else:
                                    st.error(f"Quality Score: {quality:.2f} ✗")
                                
                                # Content display
                                st.text_area(
                                    f"{format_type.upper()} Content",
                                    content,
                                    height=400,
                                    key=f"generated_{format_type}"
                                )
                                
                                # Copy button (using download as workaround)
                                st.download_button(
                                    "📋 Download",
                                    content,
                                    file_name=f"{format_type}_{result['source_title'][:30]}.txt",
                                    key=f"download_{format_type}"
                                )
                            else:
                                st.error(f"Failed to generate {format_type}")
                    
                    # Show analysis
                    with st.expander("🔍 Content Analysis"):
                        st.json(result['analysis'])
                    
                    # Show errors if any
                    if result['errors']:
                        with st.expander("⚠️ Errors"):
                            for error in result['errors']:
                                st.error(error)
                else:
                    st.error("❌ Repurposing failed")
                    for error in result['errors']:
                        st.error(error)
                        
            except Exception as e:
                st.error(f"Generation failed: {e}")
                st.code(traceback.format_exc())


# Page: Content Library
def content_library_page(client):
    """Content library with browsing and filtering."""
    st.title("📚 Content Library")
    st.markdown("Browse and filter your marketing content collection.")
    
    # Get collection stats
    try:
        stats = search.get_content_stats(client)
        
        # Display stats
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Content", stats['total'])
        col2.metric("Content Types", len(stats['by_content_type']))
        col3.metric("Personas", len(stats['by_persona']))
        col4.metric("Channels", len(stats['by_channel']))
        
        # Show distribution
        with st.expander("📊 Content Distribution"):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**By Content Type:**")
                for ct, count in sorted(stats['by_content_type'].items()):
                    st.write(f"- {ct}: {count}")
            with col2:
                st.markdown("**By Persona:**")
                for persona, count in sorted(stats['by_persona'].items()):
                    st.write(f"- {persona}: {count}")
        
        st.markdown("---")
        
        # Filters
        st.markdown("### 🔍 Filters")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            filter_type = st.selectbox(
                "Content Type",
                ["All"] + list(stats['by_content_type'].keys())
            )
        
        with col2:
            filter_persona = st.selectbox(
                "Persona",
                ["All"] + list(stats['by_persona'].keys())
            )
        
        with col3:
            filter_stage = st.selectbox(
                "Funnel Stage",
                ["All", "awareness", "consideration", "decision", "retention"]
            )
        
        # Fetch and display content
        st.markdown("### 📋 Content List")
        
        # Build filters
        filters = None
        from weaviate.classes.query import Filter
        
        if filter_type != "All":
            filters = Filter.by_property("content_type").equal(filter_type)
        if filter_persona != "All":
            persona_filter = Filter.by_property("persona").equal(filter_persona)
            filters = persona_filter if filters is None else filters & persona_filter
        if filter_stage != "All":
            stage_filter = Filter.by_property("funnel_stage").equal(filter_stage)
            filters = stage_filter if filters is None else filters & stage_filter
        
        # Get content
        result = search.list_all_content(client, limit=50, filters=filters)
        items = result['items']
        
        if items:
            st.write(f"Showing {len(items)} of {result['total']} items")
            
            # Display as table
            for item in items:
                with st.expander(f"**{item['title']}**"):
                    col1, col2 = st.columns([3, 1])
                    
                    with col1:
                        st.markdown(f"**Summary:** {item.get('summary', 'No summary')}")
                        st.markdown(f"**Type:** {item['content_type']} | **Persona:** {item['persona']}")
                        st.markdown(f"**Funnel Stage:** {item['funnel_stage']} | **Channel:** {item['channel']}")
                        if item.get('topics'):
                            topics = item.get('topics', [])
                            if isinstance(topics, list):
                                st.markdown(f"**Topics:** {', '.join(topics)}")
                        st.markdown(f"**Performance:** {item['performance_score']}/100")
                        st.markdown(f"**Created:** {item.get('created_at', 'Unknown')}")
                    
                    with col2:
                        st.markdown(f"**UUID:**")
                        st.code(item['uuid'], language=None)
                        if st.button("♻️ Repurpose", key=f"lib_repurpose_{item['uuid']}"):
                            st.session_state.selected_content_id = item['uuid']
                            st.session_state.page_nav = _PAGE_REPURPOSE
                            st.rerun()
        else:
            st.info("No content found with selected filters.")
    
    except Exception as e:
        st.error(f"Failed to load content: {e}")
        st.code(traceback.format_exc())


# Main app
def main():
    """Main application entry point."""
    # Initialize session state
    init_session_state()
    
    # Get authenticator
    authenticator = get_authenticator()
    
    # Check authentication
    if not st.session_state.get("authentication_status"):
        # Show login page
        username, is_authenticated = login_page(authenticator)
        if not is_authenticated:
            st.stop()
    
    # Get current user info
    current_user = get_current_user()
    
    # Sidebar
    with st.sidebar:
        st.title("🎯 Content Intelligence Hub")
        
        # User info and logout
        if current_user:
            st.markdown(f"**👤 {current_user['name']}**")
            st.caption(f"Role: {current_user['role']}")
            logout_button(authenticator, location="sidebar")
        
        st.markdown("---")
        
        # Page navigation
        page = st.radio(
            "Navigation",
            ["🔍 Discovery", _PAGE_REPURPOSE, "📚 Content Library"],
            key="page_nav"
        )
        
        st.markdown("---")
        
        # Connection status
        st.markdown("### Connection Status")
        
        # Initialize clients
        client = get_weaviate_client()
        
        if client:
            st.success("✓ Weaviate Connected")
            
            # Get collection info
            try:
                from scripts.schema import get_collection_info
                info = get_collection_info(client)
                if info['exists']:
                    st.info(f"📊 {info['count']} content items")
                else:
                    st.warning("⚠ Collection not created yet")
                    st.markdown("Run: `python schema.py create`")
            except Exception as e:
                st.error(f"Collection check failed: {e}")
            
            # Initialize agents
            query_agent = get_query_agent(client)
            repurpose_agent = get_repurpose_agent(client)
            
            if query_agent:
                st.success("✓ Query Agent Ready")
            else:
                st.error("✗ Query Agent Failed")
            
            if repurpose_agent:
                st.success("✓ Repurpose Agent Ready")
            else:
                st.error("✗ Repurpose Agent Failed")
        else:
            st.error("✗ Weaviate Connection Failed")
            st.stop()
        
        st.markdown("---")
        st.markdown("**Stack:**")
        st.markdown("- Weaviate Cloud")
        st.markdown("- OpenAI GPT-4o-mini")
        st.markdown("- LangGraph")
        st.markdown("- Streamlit")
        
        # Version info
        st.markdown("---")
        st.caption(f"v{config.APP_VERSION}")
    
    # Route to selected page
    if page == "🔍 Discovery":
        discovery_page(client, query_agent)
    elif page == _PAGE_REPURPOSE:
        repurpose_page(client, repurpose_agent)
    elif page == "📚 Content Library":
        content_library_page(client)


if __name__ == "__main__":
    main()
