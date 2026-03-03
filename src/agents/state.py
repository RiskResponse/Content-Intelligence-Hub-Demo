"""
LangGraph state definitions for the content repurpose agent.

The RepurposeState tracks the full workflow from fetching source content
through analysis, generation, and quality review.
"""

from typing import TypedDict, Annotated, Dict, List, Any
from langgraph.graph.message import add_messages


class RepurposeState(TypedDict):
    """
    State schema for the content repurpose workflow.
    
    This state is passed through all nodes in the LangGraph workflow
    and accumulates information at each step.
    """
    # Conversation messages for LLM interactions
    messages: Annotated[list, add_messages]
    
    # Input parameters
    source_content_id: str  # UUID of the source content
    requested_formats: List[str]  # List of formats to generate: linkedin, email, twitter, summary
    
    # Customization parameters
    tone: str  # User-selected tone: professional, casual, technical, friendly
    custom_instructions: Dict[str, str]  # Format-specific custom instructions
    
    # Fetched data
    source_content: Dict[str, Any]  # Full source content from database
    similar_content: List[Dict[str, Any]]  # Similar content for context
    
    # Analysis results
    content_analysis: Dict[str, Any]  # Extracted themes, audience, tone, CTAs
    
    # Generated outputs
    generated_content: Dict[str, str]  # format -> generated content
    
    # Quality assessment
    quality_scores: Dict[str, float]  # format -> quality score (0-1)
    
    # Status tracking
    current_step: str  # Current node in the workflow
    errors: List[str]  # Any errors encountered


def create_initial_state(
    content_id: str,
    formats: List[str],
    tone: str = "professional",
    custom_instructions: Dict[str, str] = None
) -> RepurposeState:
    """
    Create an initial state for the repurpose workflow.
    
    Args:
        content_id: UUID of the source content
        formats: List of formats to generate (linkedin, email, twitter, summary)
        tone: User-selected tone (default: professional)
        custom_instructions: Optional format-specific instructions
        
    Returns:
        Initial RepurposeState with defaults
    """
    return {
        "messages": [],
        "source_content_id": content_id,
        "requested_formats": formats,
        "tone": tone,
        "custom_instructions": custom_instructions or {},
        "source_content": {},
        "similar_content": [],
        "content_analysis": {},
        "generated_content": {},
        "quality_scores": {},
        "current_step": "start",
        "errors": []
    }


# Valid format types
VALID_FORMATS = ["linkedin", "email", "twitter", "summary"]


def validate_formats(formats: List[str]) -> List[str]:
    """
    Validate and filter requested formats.
    
    Args:
        formats: List of requested format strings
        
    Returns:
        List of valid formats
    """
    return [f for f in formats if f.lower() in VALID_FORMATS]
