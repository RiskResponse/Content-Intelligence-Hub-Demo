# Content-First UI Redesign

**Goal:** Redesign the Content Intelligence Hub from a tool-centric three-page layout to a content-first dashboard that matches how marketers actually work — browse, search, click, repurpose.

**Audience:** Marketing team (non-technical). No UUIDs, no developer jargon, no emoji icons.

**Framework:** Streamlit (unchanged).

---

## Page Structure

Three views replacing the current three pages:

| View | Purpose | Nav entry? |
|------|---------|------------|
| Dashboard | Landing page. Stats, top performers, filterable content list as cards. Quick search bar. | Yes |
| Search | Natural language discovery. AI answer + result cards. | Yes |
| Content Detail | Single content item with metadata, body, similar content, and inline repurpose tool. | No (reached by clicking any card) |

Repurpose is no longer a separate page. It lives inside Content Detail as a right-column panel.

## Navigation Flow

```
Dashboard --> click card --> Content Detail (with Repurpose)
    |
    +--> Search --> click result --> Content Detail (with Repurpose)
```

Back buttons return to the originating page (Dashboard or Search) via session state.

## Sidebar

Minimal:
- App name
- User name, role, logout
- Two nav items: Dashboard, Search
- "System" expander at bottom (connection status, version) — hidden by default

No stack list, no connection badges, no version in the main view.

## Dashboard Page

Top to bottom:
1. **Search bar** (full width) — typing and pressing Enter or clicking Search navigates to the Search page with results
2. **Stats row** — Total content, Content types, Personas, Avg performance (4 metrics)
3. **Two-column section** — Top performers (top 5 by performance score) | Content distribution by type
4. **Filterable content list** — Inline dropdowns (Content Type, Persona, Funnel Stage) above a card list of all content

## Search Page

Top to bottom:
1. **Search bar** with Search button
2. **AI answer block** — highlighted container with the natural language answer
3. **Result count**
4. **Result cards** — same card format as Dashboard

Query metadata available in a collapsed expander for debugging.

## Content Detail Page

Two-column layout:

**Left column (content):**
- Back link (to Dashboard or Search)
- Title
- Metadata line: type, persona, funnel stage, performance score
- Topics
- Summary
- Body (full text)
- Similar content (small cards, clickable)

**Right column (repurpose):**
- Format checkboxes: LinkedIn, Email, Twitter, Summary
- Tone selector dropdown
- Advanced settings expander (general instructions, format-specific instructions)
- Generate button
- Generated content in tabs with quality scores and download buttons

## Card Component

Used everywhere a content item is displayed. Consistent format:

```
┌──────────┬─────────────────────────────────────┐
│ blog     │ AI-Powered DevOps: Automating the   │
│          │ Software Delivery Pipeline           │
│          │ developer · awareness · 92/100       │
└──────────┴─────────────────────────────────────┘
```

- Content type as a colored text label (left side)
- Title (bold)
- Metadata line: persona, funnel stage, performance score
- Entire card is clickable (navigates to Content Detail)
- Built with `st.container` + minimal custom CSS via `st.markdown(unsafe_allow_html=True)`

## Visual Conventions

- Content type labels colored by type (blog=blue, case_study=green, email=orange, etc.) using inline CSS
- Performance scores: plain number `/100`, green text for 80+
- No emoji anywhere
- No progress bars, gauges, or decorative elements
- Clean typography, generous whitespace

## Removed from Current UI

- Emoji icons on all headings and buttons
- UUID display and manual UUID entry
- Separate Repurpose page
- Sidebar connection status badges
- Sidebar stack/technology list
- Sidebar version number (moves to System expander)
- Example queries expander (replace with placeholder text in search bar)
