import json
import re
import asyncio
from datetime import datetime
from typing import AsyncGenerator, Dict, Any, List, Optional
from urllib.parse import urlparse

from ..config import settings, get_dynamic_settings
from ..logging.logger import logger
from ..schemas.research import ResearchRequest, ResearchReport, CompanyOverview, Competitor
from ..crawler.crawler import WebCrawler
from ..integrations.serper_service import SerperService
from ..integrations.openrouter_service import OpenRouterService
from ..integrations.discord_service import DiscordService
from ..pdf.generator import PDFGenerator

# In-memory reports cache: domain -> {"report": ResearchReport, "pdf": bytes}
REPORTS_CACHE: Dict[str, Dict[str, Any]] = {}
# Session history cache: list of domains searched in this run
SESSION_HISTORY: List[Dict[str, str]] = []

class ResearchManager:
    def __init__(self):
        self.crawler = WebCrawler()
        self.serper = SerperService()
        self.openrouter = OpenRouterService()
        
    def _normalize_domain(self, website_url: str) -> str:
        """Helper to get a clean domain key."""
        try:
            parsed = urlparse(website_url)
            netloc = parsed.netloc or parsed.path
            netloc = netloc.lower().replace("www.", "")
            return netloc.split('/')[0]
        except Exception:
            return website_url.lower()

    def _extract_competitors_from_report(self, text: str, fallback: List[Competitor]) -> tuple[str, List[Competitor]]:
        """Parse out the competitor JSON from the end of the OpenRouter Markdown output."""
        pattern = r'===COMPETITORS_JSON===\s*(.*?)\s*===END_COMPETITORS_JSON==='
        match = re.search(pattern, text, re.DOTALL)
        
        # Strip the JSON segment to keep only clean markdown report
        clean_markdown = re.sub(pattern, "", text, flags=re.DOTALL).strip()
        
        # If wrapped in code fences, strip those too
        code_fence_pattern = r'```json\s*(.*?)\s*```'
        clean_markdown = re.sub(code_fence_pattern, "", clean_markdown, flags=re.DOTALL).strip()
        
        if not match:
            # Check if JSON is wrapped inside markdown code block
            sub_pattern = r'```json\s*===COMPETITORS_JSON===\s*(.*?)\s*===END_COMPETITORS_JSON===\s*```'
            match = re.search(sub_pattern, text, re.DOTALL)
            if match:
                clean_markdown = re.sub(sub_pattern, "", text, flags=re.DOTALL).strip()

        if match:
            json_str = match.group(1).strip()
            # Remove any raw markdown backticks that the model might have appended
            json_str = json_str.strip('`').replace('json', '').strip()
            try:
                data = json.loads(json_str)
                competitors = []
                for item in data:
                    competitors.append(Competitor(
                        name=item.get("name", "Unknown Competitor"),
                        website=item.get("website", "https://"),
                        reason=item.get("reason", "Alternative service provider"),
                        industry=item.get("industry", "Technology"),
                        products=item.get("products", "Software & Services"),
                        country=item.get("country", "US")
                    ))
                return clean_markdown, competitors
            except Exception as e:
                logger.error(f"Error parsing AI competitor JSON: {str(e)}. String was: {json_str}")
        
        return clean_markdown, fallback

    async def perform_research(self, request: ResearchRequest) -> AsyncGenerator[str, None]:
        """Orchestrate research steps and yield status updates + markdown stream via SSE format."""
        
        # 1. Resolve Website URL
        website = request.website_url
        company_name = request.company_name
        
        if not website and not company_name:
            yield f"data: {json.dumps({'type': 'error', 'message': 'Either company name or website URL is required.'})}\n\n"
            return

        yield f"data: {json.dumps({'type': 'status', 'message': '🔍 Initiating company validation...'})}\n\n"
        await asyncio.sleep(0.3)

        # 2. Serper Search to find website if missing
        if not website:
            website = await self.serper.find_official_website(company_name)
            if not website:
                yield f"data: {json.dumps({'type': 'error', 'message': f'Could not find a valid official website for: {company_name}. Please provide a URL directly.'})}\n\n"
                return
            yield f"data: {json.dumps({'type': 'status', 'message': f'🌐 Found official website: {website}'})}\n\n"
        
        # 3. Clean up company name if it's a URL
        if not company_name:
            parsed_web = urlparse(website)
            domain = parsed_web.netloc or parsed_web.path
            company_name = domain.replace("www.", "").split('.')[0].capitalize()

        domain_key = self._normalize_domain(website)

        # 4. Fetch company public metadata in parallel with starting crawler
        yield f"data: {json.dumps({'type': 'status', 'message': '📊 Collecting public records and Google news listings...'})}\n\n"
        
        public_task = asyncio.create_task(self.serper.fetch_company_details(company_name, website))
        competitors_task = asyncio.create_task(self.serper.find_competitors(company_name, website))
        
        # 5. Crawler Execution
        yield f"data: {json.dumps({'type': 'status', 'message': '🕸️ Starting deep recursive crawler (respecting robots.txt)...'})}\n\n"
        
        try:
            crawled_pages = await self.crawler.crawl(website)
            yield f"data: {json.dumps({'type': 'status', 'message': f'✅ Successfully crawled {len(crawled_pages)} pages from website.'})}\n\n"
        except Exception as e:
            logger.error(f"Crawler error: {str(e)}")
            crawled_pages = {website: "Website indexing failed or timed out."}
            yield f"data: {json.dumps({'type': 'status', 'message': '⚠️ Website crawler failed. Proceeding with public records only.'})}\n\n"

        # Wait for Serper searches to finish
        public_info = await public_task
        fallback_competitors = await competitors_task
        
        yield f"data: {json.dumps({'type': 'status', 'message': f'⚔️ Identified {len(fallback_competitors)} potential competitor links.'})}\n\n"

        # Update company overview structure
        overview = CompanyOverview(
            name=company_name,
            website=website,
            hq=public_info.get("hq"),
            address=public_info.get("address"),
            phone=public_info.get("phone"),
            email=public_info.get("email"),
            founders=public_info.get("founders"),
            linkedin=public_info.get("linkedin"),
            technologies=public_info.get("technologies"),
            funding=public_info.get("funding"),
            recent_news=public_info.get("recent_news", [])
        )

        # 6. Call OpenRouter model streaming
        yield f"data: {json.dumps({'type': 'status', 'message': '🤖 Sending data to OpenRouter for intelligence report generation...'})}\n\n"
        
        from ..prompts.templates import get_research_system_prompt, get_research_user_prompt
        
        system_prompt = get_research_system_prompt()
        user_prompt = get_research_user_prompt(company_name, website, public_info, crawled_pages)
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        full_ai_response = ""
        try:
            async for chunk in self.openrouter.stream_completion(messages, request.model):
                full_ai_response += chunk
                # Yield text delta
                yield f"data: {json.dumps({'type': 'content', 'delta': chunk})}\n\n"
        except Exception as e:
            logger.error(f"OpenRouter stream error: {str(e)}")
            yield f"data: {json.dumps({'type': 'error', 'message': f'LLM Report Generation failed: {str(e)}'})}\n\n"
            return

        # 7. Extract competitors and finalize report
        yield f"data: {json.dumps({'type': 'status', 'message': '📋 Formatting final report and competitor maps...'})}\n\n"
        
        clean_markdown, parsed_competitors = self._extract_competitors_from_report(
            full_ai_response, fallback_competitors
        )
        
        # If OpenRouter returned no competitors, use the Serper fallback
        if not parsed_competitors:
            parsed_competitors = fallback_competitors

        report = ResearchReport(
            company_info=overview,
            markdown_report=clean_markdown,
            competitors=parsed_competitors,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        # 8. Get dynamic settings (for PDF custom names & Discord hooks)
        dyn_settings = get_dynamic_settings()
        applicant_name = dyn_settings.get("applicant_name") or settings.applicant_name or "Applicant"
        applicant_email = dyn_settings.get("applicant_email") or settings.applicant_email or "applicant@example.com"

        # 9. PDF Generation
        yield f"data: {json.dumps({'type': 'status', 'message': '📄 Building premium PDF document...'})}\n\n"
        try:
            pdf_bytes = PDFGenerator.generate_report_pdf(report, applicant_name, applicant_email)
        except Exception as e:
            logger.error(f"PDF compilation error: {str(e)}")
            pdf_bytes = b""
            yield f"data: {json.dumps({'type': 'status', 'message': '⚠️ PDF Generation failed, skipping download compilation.'})}\n\n"

        # 10. Cache Report & PDF
        REPORTS_CACHE[domain_key] = {
            "report": report,
            "pdf": pdf_bytes
        }

        # Update Session History
        session_item = {"name": company_name, "domain": domain_key, "website": website}
        if session_item not in SESSION_HISTORY:
            SESSION_HISTORY.append(session_item)

        # 11. Discord bot upload (if configured)
        discord_uploaded = False
        discord_bot_token = dyn_settings.get("discord_bot_token") or settings.discord_bot_token
        discord_channel_id = dyn_settings.get("discord_channel_id") or settings.discord_channel_id
        
        if discord_bot_token and discord_channel_id and pdf_bytes:
            yield f"data: {json.dumps({'type': 'status', 'message': '💬 Dispatching report to Discord channel...'})}\n\n"
            filename = f"{company_name.lower().replace(' ', '_')}_research_report.pdf"
            discord_uploaded = await DiscordService.upload_report_to_discord(
                company_name=company_name,
                pdf_bytes=pdf_bytes,
                filename=filename,
                bot_token=discord_bot_token,
                channel_id=discord_channel_id,
                applicant_name=applicant_name
            )

        # 12. Final yield done
        yield f"data: {json.dumps({'type': 'done', 'domain': domain_key, 'discord_uploaded': discord_uploaded})}\n\n"
