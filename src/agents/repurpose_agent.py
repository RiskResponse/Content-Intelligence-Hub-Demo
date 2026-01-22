"""
LangGraph-based content repurposing agent.

Multi-step workflow:
1. Fetch Source: Retrieve content from Weaviate
2. Analyze Content: Extract themes, tone, audience, CTAs
3. Generate Formats: Create requested output formats in parallel
4. Review & Refine: Quality check and ensure consistency
"""

from typing import Dict, Any
import weaviate
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage

from .state import RepurposeState, create_initial_state, validate_formats
from .tools import (
    get_content_by_id,
    get_similar_content,
    analyze_content,
    generate_linkedin_post,
    generate_email,
    generate_twitter_thread,
    generate_summary,
    assess_quality
)


def create_repurpose_agent(client: weaviate.WeaviateClient):
    """
    Create the content repurposing agent graph.
    
    Args:
        client: Connected Weaviate client
        
    Returns:
        Compiled LangGraph workflow
    """
    # Define workflow nodes
    
    def fetch_source_node(state: RepurposeState) -> RepurposeState:
        """Fetch source content from Weaviate."""
        print(f"📥 Fetching source content: {state['source_content_id']}")
        
        try:
            # Fetch the source content
            content = get_content_by_id(client, state['source_content_id'])
            
            if not content:
                state['errors'].append(f"Content not found: {state['source_content_id']}")
                return state
            
            state['source_content'] = content
            
            # Also fetch similar content for context
            similar = get_similar_content(client, state['source_content_id'], limit=3)
            state['similar_content'] = similar
            
            state['current_step'] = 'fetch_complete'
            print(f"✓ Fetched: {content.get('title', 'Unknown')}")
            
        except Exception as e:
            state['errors'].append(f"Fetch error: {str(e)}")
            print(f"✗ Fetch error: {e}")
        
        return state
    
    def analyze_content_node(state: RepurposeState) -> RepurposeState:
        """Analyze content to extract key information."""
        print(f"🔍 Analyzing content...")
        
        if not state['source_content']:
            state['errors'].append("No source content to analyze")
            return state
        
        try:
            analysis = analyze_content(state['source_content'])
            state['content_analysis'] = analysis
            state['current_step'] = 'analysis_complete'
            
            print(f"✓ Analysis complete")
            print(f"  - Themes: {analysis.get('themes', 'N/A')[:80]}...")
            print(f"  - Tone: {analysis.get('tone', 'N/A')[:50]}...")
            
            # Add analysis summary to messages
            state['messages'].append(
                HumanMessage(content=f"Content analyzed. Key themes: {analysis.get('themes', '')}")
            )
            
        except Exception as e:
            state['errors'].append(f"Analysis error: {str(e)}")
            print(f"✗ Analysis error: {e}")
        
        return state
    
    def generate_formats_node(state: RepurposeState) -> RepurposeState:
        """Generate requested content formats."""
        print(f"✨ Generating formats: {', '.join(state['requested_formats'])}")
        
        if not state['content_analysis']:
            state['errors'].append("No analysis available for generation")
            return state
        
        source = state['source_content']
        analysis = state['content_analysis']
        tone = state.get('tone', 'professional')
        custom_instructions = state.get('custom_instructions', {})
        
        # Generate each requested format
        for format_type in state['requested_formats']:
            try:
                print(f"  - Generating {format_type}... (tone: {tone})")
                
                # Get format-specific custom instructions
                format_instructions = custom_instructions.get(format_type, '')
                
                if format_type == 'linkedin':
                    content = generate_linkedin_post(source, analysis, tone, format_instructions)
                elif format_type == 'email':
                    content = generate_email(source, analysis, tone, format_instructions)
                elif format_type == 'twitter':
                    content = generate_twitter_thread(source, analysis, tone, format_instructions)
                elif format_type == 'summary':
                    content = generate_summary(source, analysis, tone, format_instructions)
                else:
                    state['errors'].append(f"Unknown format: {format_type}")
                    continue
                
                state['generated_content'][format_type] = content
                print(f"  ✓ Generated {format_type} ({len(content)} chars)")
                
            except Exception as e:
                state['errors'].append(f"Generation error ({format_type}): {str(e)}")
                print(f"  ✗ Error generating {format_type}: {e}")
        
        state['current_step'] = 'generation_complete'
        return state
    
    def review_refine_node(state: RepurposeState) -> RepurposeState:
        """Review and assess quality of generated content."""
        print(f"🔎 Reviewing generated content...")
        
        source = state['source_content']
        
        for format_type, content in state['generated_content'].items():
            try:
                score = assess_quality(content, format_type, source)
                state['quality_scores'][format_type] = score
                
                status = "✓" if score >= 0.7 else "⚠"
                print(f"  {status} {format_type}: {score:.2f}")
                
            except Exception as e:
                state['errors'].append(f"Quality assessment error ({format_type}): {str(e)}")
                print(f"  ✗ Error assessing {format_type}: {e}")
        
        state['current_step'] = 'complete'
        print(f"✓ Repurposing complete!")
        
        return state
    
    # Build the workflow graph
    workflow = StateGraph(RepurposeState)
    
    # Add nodes
    workflow.add_node("fetch_source", fetch_source_node)
    workflow.add_node("analyze_content", analyze_content_node)
    workflow.add_node("generate_formats", generate_formats_node)
    workflow.add_node("review_refine", review_refine_node)
    
    # Define edges (workflow sequence)
    workflow.set_entry_point("fetch_source")
    workflow.add_edge("fetch_source", "analyze_content")
    workflow.add_edge("analyze_content", "generate_formats")
    workflow.add_edge("generate_formats", "review_refine")
    workflow.add_edge("review_refine", END)
    
    # Compile the graph
    return workflow.compile()


def repurpose_content(
    agent,
    content_id: str,
    formats: list[str],
    tone: str = "professional",
    custom_instructions: Dict[str, str] = None
) -> Dict[str, Any]:
    """
    Run the repurposing workflow for a content item.
    
    Args:
        agent: Compiled repurpose agent
        content_id: UUID of the source content
        formats: List of formats to generate (linkedin, email, twitter, summary)
        tone: User-selected tone (professional, casual, technical, friendly)
        custom_instructions: Optional format-specific custom instructions
        
    Returns:
        Dictionary with generated content and metadata
    """
    # Validate formats
    valid_formats = validate_formats(formats)
    if not valid_formats:
        raise ValueError(f"No valid formats provided. Valid: linkedin, email, twitter, summary")
    
    # Create initial state
    initial_state = create_initial_state(content_id, valid_formats, tone, custom_instructions or {})
    
    # Run the workflow
    print(f"\n{'='*70}")
    print(f"🔄 Starting Content Repurposing Workflow")
    print(f"{'='*70}")
    print(f"Source: {content_id}")
    print(f"Formats: {', '.join(valid_formats)}\n")
    
    final_state = agent.invoke(initial_state)
    
    # Extract results
    result = {
        "content_id": content_id,
        "source_title": final_state['source_content'].get('title', 'Unknown'),
        "formats": valid_formats,
        "generated": final_state['generated_content'],
        "quality_scores": final_state['quality_scores'],
        "analysis": final_state['content_analysis'],
        "errors": final_state['errors'],
        "success": len(final_state['generated_content']) > 0
    }
    
    print(f"\n{'='*70}")
    print(f"📊 Repurposing Summary")
    print(f"{'='*70}")
    print(f"Generated: {len(final_state['generated_content'])}/{len(valid_formats)} formats")
    if final_state['errors']:
        print(f"Errors: {len(final_state['errors'])}")
    print()
    
    return result


if __name__ == "__main__":
    """CLI for testing the repurpose agent."""
    import sys
    from src.weaviate_client import create_client, close_client
    
    if len(sys.argv) < 3:
        print("Usage: python -m agents.repurpose_agent <content_id> <format1> [format2] ...")
        print("\nFormats: linkedin, email, twitter, summary")
        print("\nExample:")
        print("  python -m agents.repurpose_agent abc-123 linkedin email twitter")
        sys.exit(1)
    
    content_id = sys.argv[1]
    formats = sys.argv[2:]
    
    client = create_client()
    
    try:
        # Create agent
        agent = create_repurpose_agent(client)
        
        # Run repurposing
        result = repurpose_content(agent, content_id, formats)
        
        # Display results
        if result['success']:
            print("Generated Content:")
            print("=" * 70)
            for format_type, content in result['generated'].items():
                print(f"\n### {format_type.upper()} ###")
                print(f"Quality Score: {result['quality_scores'].get(format_type, 0):.2f}")
                print("-" * 70)
                print(content)
                print()
        else:
            print("❌ Repurposing failed")
            for error in result['errors']:
                print(f"  - {error}")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    finally:
        close_client(client)
