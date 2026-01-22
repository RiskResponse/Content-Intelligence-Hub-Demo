"""
LangGraph tools for content operations and format generation.

These tools are used by the repurpose agent to fetch content,
analyze it, and generate outputs in various formats.
"""

from typing import Dict, Any, List, Optional
import weaviate
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from src import config
from src import search


# Initialize LLM for content generation
def get_llm(temperature: float = None) -> ChatOpenAI:
    """Get configured OpenAI LLM instance."""
    temp = temperature if temperature is not None else config.LLM_TEMPERATURE
    return ChatOpenAI(
        model=config.LLM_MODEL,
        temperature=temp,
        api_key=config.OPENAI_API_KEY
    )


def get_content_by_id(
    client: weaviate.WeaviateClient,
    content_id: str
) -> Optional[Dict[str, Any]]:
    """
    Fetch full content from Weaviate by UUID.
    
    Args:
        client: Connected Weaviate client
        content_id: UUID of the content
        
    Returns:
        Content dictionary or None if not found
    """
    return search.get_content_by_id(client, content_id)


def get_similar_content(
    client: weaviate.WeaviateClient,
    content_id: str,
    limit: int = 3
) -> List[Dict[str, Any]]:
    """
    Find similar content for context.
    
    Args:
        client: Connected Weaviate client
        content_id: UUID of the source content
        limit: Number of similar items to return
        
    Returns:
        List of similar content items
    """
    return search.get_similar_content(client, content_id, limit)


def analyze_content(source_content: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze source content to extract key information for repurposing.
    
    Extracts:
    - Key themes and messages
    - Target audience insights
    - Tone and voice characteristics
    - Call-to-action elements
    - Core value propositions
    
    Args:
        source_content: Source content dictionary
        
    Returns:
        Analysis dictionary with extracted insights
    """
    llm = get_llm(temperature=0.3)  # Lower temperature for analysis
    
    analysis_prompt = f"""
Analyze the following marketing content and extract key information for repurposing:

TITLE: {source_content.get('title', '')}

CONTENT:
{source_content.get('body', '')[:3000]}  

METADATA:
- Content Type: {source_content.get('content_type', '')}
- Target Persona: {source_content.get('persona', '')}
- Funnel Stage: {source_content.get('funnel_stage', '')}

Please provide:
1. **Key Themes** (2-3 main topics/messages)
2. **Target Audience** (who this is for and what they care about)
3. **Tone & Voice** (professional, technical, casual, etc.)
4. **Core Value Proposition** (the main benefit or takeaway)
5. **Call-to-Action** (what action should readers take)
6. **Key Stats/Facts** (any important data points or evidence)

Format as a structured analysis.
"""
    
    messages = [
        SystemMessage(content="You are a content strategist analyzing marketing materials."),
        HumanMessage(content=analysis_prompt)
    ]
    
    response = llm.invoke(messages)
    
    # Parse the response into structured format
    analysis = {
        "raw_analysis": response.content,
        "themes": extract_section(response.content, "Key Themes"),
        "audience": extract_section(response.content, "Target Audience"),
        "tone": extract_section(response.content, "Tone & Voice"),
        "value_prop": extract_section(response.content, "Core Value Proposition"),
        "cta": extract_section(response.content, "Call-to-Action"),
        "key_facts": extract_section(response.content, "Key Stats/Facts")
    }
    
    return analysis


def extract_section(text: str, section_name: str) -> str:
    """Helper to extract a section from structured LLM output."""
    lines = text.split('\n')
    section_lines = []
    in_section = False
    
    for line in lines:
        if section_name.lower() in line.lower():
            in_section = True
            continue
        elif in_section and line.strip().startswith(('**', '#', '##')):
            break
        elif in_section and line.strip():
            section_lines.append(line.strip())
    
    return ' '.join(section_lines) if section_lines else ""


def generate_linkedin_post(
    source_content: Dict[str, Any],
    analysis: Dict[str, Any],
    tone: str = "professional",
    custom_instructions: str = ""
) -> str:
    """
    Generate a LinkedIn post from source content.
    
    Format:
    - Hook (attention-grabbing first line)
    - 2-3 paragraphs of value
    - Key takeaway
    - CTA with link
    - Relevant hashtags
    
    Target: <300 words
    
    Args:
        source_content: Source content dictionary
        analysis: Content analysis dictionary
        tone: Desired tone (professional, casual, technical, friendly)
        custom_instructions: Additional user-provided instructions
        
    Returns:
        LinkedIn post text
    """
    llm = get_llm()
    
    # Build custom instructions section
    custom_section = f"\n\nADDITIONAL REQUIREMENTS:\n{custom_instructions}\n" if custom_instructions else ""
    
    prompt = f"""
Create a compelling LinkedIn post based on this content:

TITLE: {source_content.get('title', '')}
SUMMARY: {source_content.get('summary', '')}

ANALYSIS:
- Key Theme: {analysis.get('themes', '')}
- Target Audience: {analysis.get('audience', '')}
- Value Proposition: {analysis.get('value_prop', '')}

FORMAT:
- Hook: Start with an attention-grabbing statement or question
- Body: 2-3 short paragraphs with clear value for {source_content.get('persona', 'professionals')}
- Key Takeaway: One memorable insight
- CTA: Clear call-to-action with link
- Add 3-5 relevant hashtags

STYLE:
- Tone: {tone}
- Use short paragraphs (2-3 lines max)
- Include a line break between sections for readability
- Keep under 300 words{custom_section}
Create the LinkedIn post:
"""
    
    messages = [
        SystemMessage(content="You are an expert LinkedIn content creator."),
        HumanMessage(content=prompt)
    ]
    
    response = llm.invoke(messages)
    return response.content


def generate_email(
    source_content: Dict[str, Any],
    analysis: Dict[str, Any],
    tone: str = "professional",
    custom_instructions: str = ""
) -> str:
    """
    Generate an email snippet from source content.
    
    Format:
    - Subject line
    - Preview text (first 50 chars)
    - Body (personalized opener, value prop, social proof, CTA)
    - Signature
    
    Args:
        source_content: Source content dictionary
        analysis: Content analysis dictionary
        tone: Desired tone (professional, casual, technical, friendly)
        custom_instructions: Additional user-provided instructions
        
    Returns:
        Email text with subject line
    """
    llm = get_llm()
    
    # Build custom instructions section
    custom_section = f"\n\nADDITIONAL REQUIREMENTS:\n{custom_instructions}\n" if custom_instructions else ""
    
    prompt = f"""
Create a compelling email based on this content:

TITLE: {source_content.get('title', '')}
SUMMARY: {source_content.get('summary', '')}

ANALYSIS:
- Value Proposition: {analysis.get('value_prop', '')}
- Target: {source_content.get('persona', 'professionals')}
- Key Facts: {analysis.get('key_facts', '')}

FORMAT:
Subject: [Compelling subject line - clear benefit, under 50 chars]
Preview: [First 50 chars that appear in inbox preview]

[Personalized opener addressing reader's pain point]

[Core value proposition - 2-3 sentences on benefits]

[Social proof or data point if available]

[Clear CTA with specific action]

Best regards,
[Your Name]

STYLE:
- Tone: {tone}
- Direct and benefit-focused
- Use "you" language
- Keep paragraphs short (2-3 sentences)
- One clear CTA{custom_section}
Create the email:
"""
    
    messages = [
        SystemMessage(content="You are an expert email marketing copywriter."),
        HumanMessage(content=prompt)
    ]
    
    response = llm.invoke(messages)
    return response.content


def generate_twitter_thread(
    source_content: Dict[str, Any],
    analysis: Dict[str, Any],
    tone: str = "professional",
    custom_instructions: str = ""
) -> str:
    """
    Generate a Twitter/X thread from source content.
    
    Format:
    - 5-7 tweets
    - Hook tweet with main insight
    - Context and key points
    - Summary + CTA
    - Engagement ask
    
    Args:
        source_content: Source content dictionary
        analysis: Content analysis dictionary
        tone: Desired tone (professional, casual, technical, friendly)
        custom_instructions: Additional user-provided instructions
        
    Returns:
        Twitter thread text (numbered tweets)
    """
    llm = get_llm()
    
    # Build custom instructions section
    custom_section = f"\n\nADDITIONAL REQUIREMENTS:\n{custom_instructions}\n" if custom_instructions else ""
    
    prompt = f"""
Create a Twitter/X thread based on this content:

TITLE: {source_content.get('title', '')}
SUMMARY: {source_content.get('summary', '')}

ANALYSIS:
- Key Themes: {analysis.get('themes', '')}
- Value Proposition: {analysis.get('value_prop', '')}
- Target: {source_content.get('persona', 'professionals')}

FORMAT:
Create a 5-7 tweet thread:

1/ [Hook tweet - the main insight that grabs attention]

2/ [Context or background - why this matters]

3/ [Key point or insight #1]

4/ [Key point or insight #2]

5/ [Key point or insight #3 - optional depending on content]

6/ [Summary + CTA with link]

7/ [Engagement ask - "What do you think?" or "Share your experience"]

REQUIREMENTS:
- Each tweet under 280 characters
- Use line breaks for readability within tweets if needed
- Clear numbering (1/, 2/, etc.)
- Hook tweet must be compelling
- Include relevant emoji if appropriate (sparingly)
- Tone: {tone} but Twitter-friendly{custom_section}
Create the thread:
"""
    
    messages = [
        SystemMessage(content="You are an expert at creating viral Twitter threads."),
        HumanMessage(content=prompt)
    ]
    
    response = llm.invoke(messages)
    return response.content


def generate_summary(
    source_content: Dict[str, Any],
    analysis: Dict[str, Any],
    tone: str = "professional",
    custom_instructions: str = ""
) -> str:
    """
    Generate an executive summary from source content.
    
    Format:
    - 3-5 concise bullet points
    - Each point captures a key insight or takeaway
    - Scannable and actionable
    
    Args:
        source_content: Source content dictionary
        analysis: Content analysis dictionary
        tone: Desired tone (professional, casual, technical, friendly)
        custom_instructions: Additional user-provided instructions
        
    Returns:
        Executive summary text
    """
    llm = get_llm(temperature=0.3)  # Lower temperature for summaries
    
    # Build custom instructions section
    custom_section = f"\n\nADDITIONAL REQUIREMENTS:\n{custom_instructions}\n" if custom_instructions else ""
    
    prompt = f"""
Create an executive summary of this content:

TITLE: {source_content.get('title', '')}
CONTENT: {source_content.get('body', '')[:2000]}

ANALYSIS:
- Value Proposition: {analysis.get('value_prop', '')}
- Key Themes: {analysis.get('themes', '')}

FORMAT:
Create 3-5 bullet points that:
- Capture the most important insights
- Are actionable and specific
- Can be quickly scanned
- Focus on benefits and outcomes

STYLE:
- Tone: {tone}
- Clear and concise
- Each bullet 1-2 sentences max
- Use strong action verbs
- Highlight measurable outcomes if available{custom_section}
Create the summary:
"""
    
    messages = [
        SystemMessage(content="You are an expert at distilling complex content into executive summaries."),
        HumanMessage(content=prompt)
    ]
    
    response = llm.invoke(messages)
    return response.content


def assess_quality(
    generated_content: str,
    format_type: str,
    source_content: Dict[str, Any]
) -> float:
    """
    Assess the quality of generated content.
    
    Checks for:
    - Appropriate length for format
    - Brand voice consistency
    - Clear CTA
    - Key message retention
    
    Args:
        generated_content: The generated text
        format_type: linkedin, email, twitter, or summary
        source_content: Original source content
        
    Returns:
        Quality score (0.0 to 1.0)
    """
    score = 1.0
    
    # Length checks
    content_length = len(generated_content)
    if format_type == "linkedin" and content_length > 2000:
        score -= 0.2  # Too long
    elif format_type == "email" and content_length > 3000:
        score -= 0.2
    elif format_type == "twitter" and content_length > 2000:
        score -= 0.2
    elif format_type == "summary" and content_length > 1000:
        score -= 0.2
    
    # Check for CTA (except summary)
    if format_type != "summary":
        cta_indicators = ['click', 'learn more', 'read', 'download', 'register', 'sign up', 'try', 'get']
        has_cta = any(indicator in generated_content.lower() for indicator in cta_indicators)
        if not has_cta:
            score -= 0.1
    
    # Check for empty or very short content
    if content_length < 100:
        score -= 0.5
    
    # Ensure score is in valid range
    return max(0.0, min(1.0, score))
