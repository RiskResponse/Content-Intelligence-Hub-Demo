# Sample Data

This directory should contain your marketing content for ingestion.

## Creating content.json

Create a file named `content.json` with an array of content objects:

```json
[
  {
    "title": "Your Content Title",
    "body": "Full content text here. This should be the complete article, post, or document text.",
    "summary": "A brief summary of the content.",
    "content_type": "blog",
    "persona": "cto",
    "funnel_stage": "consideration",
    "channel": "website",
    "topics": ["cloud", "technology", "infrastructure"],
    "performance_score": 85,
    "url": "https://example.com/content",
    "created_at": "2025-01-15T10:00:00Z"
  }
]
```

## Field Specifications

### Required Fields

- **title** (string): Content title or headline
- **body** (string): Full content text (this gets vectorized for semantic search)
- **content_type** (string): One of:
  - `blog`
  - `case_study`
  - `email`
  - `social_post`
  - `landing_page`
  - `whitepaper`

### Optional Fields

- **summary** (string): Short description or summary
- **persona** (string): Target audience persona (e.g., `cto`, `cfo`, `developer`, `marketing_leader`)
- **funnel_stage** (string): One of:
  - `awareness`
  - `consideration`
  - `decision`
  - `retention`
- **channel** (string): Distribution channel (e.g., `website`, `linkedin`, `email`, `twitter`, `youtube`)
- **topics** (array of strings): Topic tags (e.g., `["cloud", "migration", "security"]`)
- **performance_score** (number): Engagement metric from 0-100
- **url** (string): Source URL if available
- **created_at** (ISO date string): Publication date

## Recommended Content Mix

For a good demo, include:
- 6 blog posts on various technical topics
- 4 case studies from different industries
- 4 email campaigns
- 4 social media posts
- 2 landing pages

Mix personas, funnel stages, and performance scores for diversity.

## Ingestion

Once you've created `content.json`, run:

```bash
python ingest.py
```

This will:
1. Load your JSON file
2. Validate each content item
3. Generate embeddings using OpenAI
4. Store in Weaviate with full-text and vector indexes

## Example Entry

Here's a complete example with all fields:

```json
{
  "title": "Complete Guide to Kubernetes for Enterprise Teams",
  "body": "Kubernetes has become the de facto standard for container orchestration in enterprises. This comprehensive guide walks through the key concepts, best practices, and real-world implementation strategies that CTOs and engineering leaders need to know when adopting Kubernetes at scale...",
  "summary": "A comprehensive guide to implementing Kubernetes in enterprise environments, covering architecture, security, scaling, and operational best practices.",
  "content_type": "blog",
  "persona": "cto",
  "funnel_stage": "consideration",
  "channel": "website",
  "topics": ["kubernetes", "containers", "devops", "infrastructure", "cloud-native"],
  "performance_score": 92,
  "url": "https://example.com/blog/kubernetes-enterprise-guide",
  "created_at": "2025-01-10T14:30:00Z"
}
```
