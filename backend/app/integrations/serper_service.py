import asyncio
import re
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
import httpx
from ..config import settings
from ..logging.logger import logger

class SerperService:
    def __init__(self):
        self.api_key = settings.serper_api_key
        self.base_url = "https://google.serper.dev/search"
        
        # Social media or catalog domains to exclude when looking for the official website
        self.social_domains = {
            "wikipedia.org", "linkedin.com", "facebook.com", "twitter.com", "x.com",
            "crunchbase.com", "instagram.com", "youtube.com", "glassdoor.com",
            "g2.com", "capterra.com", "trustpilot.com", "bloomberg.com", "github.com",
            "reddit.com", "medium.com", "pitchbook.com", "ycombinator.com"
        }

    async def _post_search(self, client: httpx.AsyncClient, query: str) -> Dict[str, Any]:
        """Make an async POST request to the Serper API."""
        if not self.api_key:
            logger.warning("Serper API key is missing. Google search features will be limited.")
            return {}

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }
        payload = {"q": query}
        
        # Retry logic
        for attempt in range(3):
            try:
                response = await client.post(self.base_url, headers=headers, json=payload, timeout=8.0)
                if response.status_code == 200:
                    return response.json()
                logger.warning(f"Serper API status {response.status_code} on attempt {attempt+1}")
            except Exception as e:
                logger.error(f"Serper API error on attempt {attempt+1}: {str(e)}")
            await asyncio.sleep(1.0)
        return {}

    def _extract_domain(self, url: str) -> str:
        """Helper to extract clean domain from url."""
        try:
            parsed = urlparse(url)
            netloc = parsed.netloc.lower()
            return netloc.replace("www.", "")
        except Exception:
            return ""

    async def find_official_website(self, company_name: str) -> Optional[str]:
        """Find the official website of a company based on name."""
        logger.info(f"Searching Serper for official website of: {company_name}")
        async with httpx.AsyncClient() as client:
            # Run search
            result = await self._post_search(client, company_name)
            
            # Check knowledge graph first
            kg = result.get("knowledgeGraph", {})
            if kg and kg.get("website"):
                website = kg.get("website")
                domain = self._extract_domain(website)
                if domain and domain not in self.social_domains:
                    logger.info(f"Found website in Knowledge Graph: {website}")
                    return website
            
            # Check organic results
            organic = result.get("organic", [])
            for item in organic:
                link = item.get("link")
                if not link:
                    continue
                domain = self._extract_domain(link)
                # Verify it's not a social media or directory link
                if domain and domain not in self.social_domains:
                    logger.info(f"Found website in Organic Results: {link}")
                    return link
                    
        logger.warning(f"Could not find valid website for company: {company_name}")
        return None

    async def fetch_company_details(self, company_name: str, website: Optional[str] = None) -> Dict[str, Any]:
        """Search Google to compile public information for the company."""
        logger.info(f"Fetching public company details from Serper for: {company_name}")
        details = {
            "hq": "Not Found",
            "address": "Not Found",
            "phone": "Not Found",
            "email": "Not Found",
            "founders": "Not Found",
            "linkedin": "Not Found",
            "technologies": "Not Found",
            "funding": "Not Found",
            "recent_news": []
        }

        async with httpx.AsyncClient() as client:
            # Query 1: Basic details / Knowledge Graph
            query1 = f"{company_name}"
            # Query 2: Founders, funding, linkedin and emails
            query2 = f"{company_name} founders funding headquarters linkedin email"
            # Query 3: Recent news
            query3 = f"{company_name} news"

            results = await asyncio.gather(
                self._post_search(client, query1),
                self._post_search(client, query2),
                self._post_search(client, query3),
                return_exceptions=True
            )

            res1 = results[0] if not isinstance(results[0], Exception) else {}
            res2 = results[1] if not isinstance(results[1], Exception) else {}
            res3 = results[2] if not isinstance(results[2], Exception) else {}

            # Parse Knowledge Graph (usually in res1)
            kg = res1.get("knowledgeGraph", {})
            if kg:
                if kg.get("headquarters"):
                    details["hq"] = kg.get("headquarters")
                elif kg.get("location"):
                    details["hq"] = kg.get("location")
                
                # Check mapping keys in KG (address, phone, founders)
                for key, val in kg.items():
                    key_lower = key.lower()
                    if "phone" in key_lower:
                        details["phone"] = val
                    elif "founder" in key_lower:
                        details["founders"] = val if isinstance(val, str) else ", ".join(val)
                    elif "funding" in key_lower or "revenue" in key_lower:
                        details["funding"] = val

            # Parse Organic Snippets from query2 for founders, address, email, linkedin, technologies
            organic2 = res2.get("organic", [])
            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
            
            for item in organic2:
                snippet = item.get("snippet", "")
                link = item.get("link", "")
                
                # LinkedIn check
                if "linkedin.com/company/" in link and details["linkedin"] == "Not Found":
                    details["linkedin"] = link
                
                # Try finding email in snippets
                emails_found = re.findall(email_pattern, snippet)
                if emails_found and details["email"] == "Not Found":
                    details["email"] = emails_found[0]

                # Address fallback
                if "address" in snippet.lower() or "headquartered in" in snippet.lower():
                    if details["address"] == "Not Found":
                        details["address"] = snippet[:150]
            
            # Parse organic snippet details from res1/res2 for technologies and funding
            all_organic = organic2 + res1.get("organic", [])
            for item in all_organic:
                snippet = item.get("snippet", "")
                if "funding" in snippet.lower() or "raised" in snippet.lower():
                    if details["funding"] == "Not Found":
                        # Attempt to extract some text
                        details["funding"] = snippet[:120]
                if "built with" in snippet.lower() or "uses technologies like" in snippet.lower() or "tech stack" in snippet.lower():
                    if details["technologies"] == "Not Found":
                        details["technologies"] = snippet[:120]

            # Parse Recent News
            news_items = res3.get("organic", [])
            news_list = []
            for item in news_items[:5]:  # Take top 5 news titles + snippets
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                link = item.get("link", "")
                if title:
                    news_list.append(f"{title} - {snippet[:150]} (Source: {link})")
            
            details["recent_news"] = news_list

        return details

    async def find_competitors(self, company_name: str, domain: str) -> List[Dict[str, Any]]:
        """Search Google to identify top competitors of the company."""
        logger.info(f"Searching Serper for competitors of: {company_name}")
        competitors = []
        
        async with httpx.AsyncClient() as client:
            query = f"{company_name} competitors alternatives"
            res = await self._post_search(client, query)
            organic = res.get("organic", [])
            
            seen_domains = {self._extract_domain(domain)}
            for item in organic:
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                link = item.get("link", "")
                
                item_domain = self._extract_domain(link)
                if not item_domain or item_domain in self.social_domains or item_domain in seen_domains:
                    continue
                
                # Check if snippet contains indicators of competitor list
                # E.g. "top 10 competitors", etc. Or parse page description
                # We will compile up to 4-5 direct competitors from high ranking pages
                # We parse names from links
                comp_name = item_domain.split('.')[0].capitalize()
                
                # Basic competitor details parsed from snippet
                competitors.append({
                    "name": comp_name,
                    "website": f"https://{item_domain}",
                    "reason": snippet[:150],
                    "industry": "Technology / Software",  # Default, AI will refine this
                    "products": "Alternative Software / Service",
                    "country": "United States" # Default, AI will refine this
                })
                seen_domains.add(item_domain)
                if len(competitors) >= 5:
                    break
                    
        return competitors
