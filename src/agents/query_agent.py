"""
Weaviate Query Agent wrapper for natural language content discovery.

The Query Agent handles:
- Natural language query interpretation
- Dynamic filter extraction from queries
- Cross-collection routing (future: multiple collections)
- Source citations in responses
- Conversational follow-ups
"""

from typing import Dict, Any, List, Optional
import weaviate
from weaviate_agents.query import QueryAgent
from src import config


def create_query_agent(client: weaviate.WeaviateClient) -> QueryAgent:
    """
    Initialize Weaviate Query Agent for content discovery.
    
    The Query Agent is configured to search the MarketingContent collection
    and can automatically extract filters from natural language queries.
    
    Args:
        client: Connected Weaviate client instance
        
    Returns:
        QueryAgent configured for MarketingContent collection
    """
    agent = QueryAgent(
        client=client,
        collections=[config.MARKETING_CONTENT_COLLECTION],
    )
    
    print(f"✓ Query Agent initialized for collection: {config.MARKETING_CONTENT_COLLECTION}")
    return agent


def discover_content(
    agent: QueryAgent,
    query: str,
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> Dict[str, Any]:
    """
    Run a discovery query and return structured results.
    
    The agent will:
    1. Interpret the natural language query
    2. Extract relevant filters (persona, content_type, funnel_stage, etc.)
    3. Execute hybrid search in Weaviate
    4. Return results with citations and applied filters
    
    Args:
        agent: Initialized QueryAgent instance
        query: Natural language query (e.g., "Find content about AI for CTOs")
        conversation_history: Optional previous conversation for follow-up queries
        
    Returns:
        Dictionary containing:
        - answer: Natural language response
        - results: List of matching content items with citations
        - filters_applied: Filters extracted from the query
        - sources: Source content referenced in the answer
        - follow_up_suggestions: Suggested follow-up queries
        
    Example queries:
        - "Find our best content about cloud migration for CTOs"
        - "What case studies do we have for the financial services industry?"
        - "Show me high-performing awareness stage content from last quarter"
        - "Which blog posts mention Kubernetes?"
    """
    from src import search
    
    # Run the query agent
    response = agent.ask(query)
    
    # Parse and structure the response
    result = {
        "query": query,
        "answer": response.final_answer if hasattr(response, 'final_answer') else str(response),
        "results": [],
        "sources": [],
        "metadata": {}
    }
    
    # Extract sources and fetch full objects
    if hasattr(response, 'sources') and response.sources:
        # Get the client from the agent to fetch full objects
        client = agent._client  # Access the client from the agent
        
        for source in response.sources:
            try:
                # Fetch full content object
                content = search.get_content_by_id(client, source.object_id)
                if content:
                    result["results"].append({
                        "uuid": content['uuid'],
                        "title": content.get('title', ''),
                        "summary": content.get('summary', ''),
                        "content_type": content.get('content_type', ''),
                        "persona": content.get('persona', ''),
                        "funnel_stage": content.get('funnel_stage', ''),
                        "performance_score": content.get('performance_score', 0),
                        "url": content.get('url', ''),
                        "properties": content
                    })
            except Exception as e:
                print(f"Warning: Could not fetch content for {source.object_id}: {e}")
        
        # Also store raw sources
        result["sources"] = [{"object_id": s.object_id, "collection": s.collection} for s in response.sources]
    
    # Extract metadata
    if hasattr(response, 'usage'):
        result["metadata"]["usage"] = str(response.usage)
    if hasattr(response, 'searches'):
        result["metadata"]["searches"] = str(response.searches)
    if hasattr(response, 'total_time'):
        result["metadata"]["total_time"] = response.total_time
    
    return result


def ask_about_content(
    agent: QueryAgent,
    question: str
) -> str:
    """
    Ask a question about the content library and get a grounded answer.
    
    This is a simpler wrapper around the Query Agent for Q&A use cases.
    
    Args:
        agent: Initialized QueryAgent instance
        question: Natural language question
        
    Returns:
        Natural language answer grounded in the content
        
    Example questions:
        - "What topics do we cover most frequently?"
        - "What content do we have for developers?"
        - "Summarize our cloud migration content"
    """
    response = agent.ask(question)
    return response.answer if hasattr(response, 'answer') else str(response)


def extract_filters_from_query(query: str) -> Dict[str, Any]:
    """
    Helper function to explicitly extract filter terms from a query.
    
    This is useful for UI display purposes to show users what filters
    were detected in their query. The Query Agent does this automatically,
    but this function can be used for transparency.
    
    Args:
        query: Natural language query
        
    Returns:
        Dictionary of detected filter terms
        
    Note: This is a simplified heuristic version. The Query Agent's
    internal filter extraction is more sophisticated.
    """
    query_lower = query.lower()
    
    filters = {}
    
    # Detect persona mentions
    personas = ['cto', 'cfo', 'developer', 'marketing leader', 'engineer']
    for persona in personas:
        if persona in query_lower:
            filters['persona'] = persona
            break
    
    # Detect content type mentions
    content_types = ['blog', 'case study', 'email', 'social post', 'landing page', 'whitepaper']
    for ct in content_types:
        if ct in query_lower:
            filters['content_type'] = ct.replace(' ', '_')
            break
    
    # Detect funnel stage mentions
    funnel_stages = ['awareness', 'consideration', 'decision', 'retention']
    for stage in funnel_stages:
        if stage in query_lower:
            filters['funnel_stage'] = stage
            break
    
    # Detect performance mentions
    if 'high-performing' in query_lower or 'best' in query_lower or 'top' in query_lower:
        filters['performance_threshold'] = 'high'
    
    return filters


if __name__ == "__main__":
    """CLI for testing the Query Agent."""
    import sys
    from src.weaviate_client import create_client, close_client
    
    if len(sys.argv) < 2:
        print("Usage: python -m agents.query_agent <query>")
        print("\nExample queries:")
        print("  - 'Find content about cloud migration for CTOs'")
        print("  - 'What case studies do we have?'")
        print("  - 'Show me high-performing awareness content'")
        sys.exit(1)
    
    query = " ".join(sys.argv[1:])
    
    client = create_client()
    
    try:
        print(f"\n🤖 Query Agent Discovery")
        print(f"{'='*70}")
        print(f"Query: {query}\n")
        
        # Create agent
        agent = create_query_agent(client)
        
        # Run discovery
        result = discover_content(agent, query)
        
        # Display results
        print(f"\n📝 Answer:")
        print(f"{result['answer']}\n")
        
        if result['results']:
            print(f"🔍 Found {len(result['results'])} results:")
            for idx, item in enumerate(result['results'], 1):
                print(f"\n{idx}. {item['title']}")
                print(f"   Type: {item['content_type']} | Persona: {item['persona']}")
                print(f"   Performance: {item['performance_score']}/100")
                if item['summary']:
                    print(f"   {item['summary'][:120]}...")
        else:
            print("No results found.")
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    finally:
        close_client(client)
