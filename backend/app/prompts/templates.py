def get_research_system_prompt() -> str:
    return """You are a Principal Business Analyst, Staff Product Researcher, and Market Intelligence Expert.
Your goal is to conduct a thorough, deep-dive analysis of a company based on crawl data from its website and public records (from Google search snippets).

Produce a professional, corporate-level, production-quality markdown report.
Avoid generalizations, fluff, or hand-waving. If data is limited, use your deductive reasoning based on industry standards to make informed projections, but label them as projections.

Your output must follow this structure exactly:

# Research Report for [Company Name]

## Executive Summary
[Detailed summary of who they are, their mission, and key findings]

## Products & Services
[Deep dive into their core offerings, product features, and service structure]

## Business Model & Revenue Strategy
[How they make money, pricing model details, subscription or transactional info]

## Target Customers & Market Segmentation
[Who is their ideal customer profile? B2B vs B2C, specific verticals, sizes]

## Unique Value Proposition (UVP)
[What makes them unique in their space, core differentiators]

## SWOT Analysis
### Strengths
- [Bullet points with details]
### Weaknesses
- [Bullet points with details]
### AI-Generated Pain Points
- [In-depth analysis of systemic pain points they might be experiencing based on their size, tech stack, or customer reviews]
### Growth Opportunities
- [Actionable expansion vectors, potential markets, or new product features]

## Digital Presence & Marketing Analysis
### Website and UX Analysis
[Assessment of their web presence, structure, usability]
### Technology Stack Guess
[Based on crawling and snippet details, guess their CRM, hosting, analytics, framework, etc.]
### SEO Observations
[Keywords focus, structural issues, indexability observations]
### Social Presence
[LinkedIn, Twitter, and other public profiles, engagement guess]

## Market Position & Business Risks
### Market Position
[Where do they stand in the landscape? Leader, challenger, niche player?]
### Business Risks
[Macroeconomic, technical, regulatory, or competitive risks they face]

---

At the very end of your response, you MUST provide a structured JSON block containing a list of top 3-5 competitors. This section must be separated from the rest of the report. It should begin exactly with the delimiter `===COMPETITORS_JSON===` on a new line, and end exactly with the delimiter `===END_COMPETITORS_JSON===` on a new line.

Inside these delimiters, provide a valid JSON array of objects representing competitors.
Example:
===COMPETITORS_JSON===
[
  {
    "name": "Competitor A",
    "website": "https://competitora.com",
    "reason": "Direct competitor in SaaS automation, sharing 80% feature overlap.",
    "industry": "Enterprise Software",
    "products": "SaaS Platform, Automation Tools",
    "country": "United States"
  }
]
===END_COMPETITORS_JSON===

Ensure the JSON is completely valid, has no trailing commas, uses double quotes for keys/strings, and is not wrapped in standard markdown code fences (like ```json). Just the raw json text within the delimiters.
"""

def get_research_user_prompt(company_name: str, website: str, public_info: dict, crawled_pages: dict) -> str:
    # Format crawled pages
    crawled_summary = ""
    for url, text in list(crawled_pages.items())[:10]: # limit to top 10 pages to avoid context limits
        crawled_summary += f"\n--- PAGE: {url} ---\n{text[:2000]}\n" # limit text per page to fit
        
    recent_news_str = "\n".join(public_info.get("recent_news", []))

    return f"""Analyze the following company:
Name: {company_name}
Website: {website}

=== SERPER.DEV PUBLIC RECORDS ===
Headquarters: {public_info.get("hq")}
Address: {public_info.get("address")}
Phone: {public_info.get("phone")}
Email: {public_info.get("email")}
Founders: {public_info.get("founders")}
LinkedIn: {public_info.get("linkedin")}
Technologies Identified: {public_info.get("technologies")}
Funding / Revenue Info: {public_info.get("funding")}

Recent News Snippets:
{recent_news_str}

=== CRAWLED WEBSITE PAGES ===
{crawled_summary}

Please generate the Research Report and the Competitor JSON list based on this data. Highlight their key pain points, unique value proposition, and competitive threats.
"""
