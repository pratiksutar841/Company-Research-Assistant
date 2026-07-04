import asyncio
import re
from urllib.parse import urlparse, urljoin, urlunparse
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
import httpx
from ..logging.logger import logger

class WebCrawler:
    def __init__(self, max_depth: int = 2, max_pages: int = 12, concurrency: int = 3, rate_limit_delay: float = 0.3):
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.concurrency = concurrency
        self.rate_limit_delay = rate_limit_delay
        self.visited_urls = set()
        self.crawled_data = {}  # URL -> clean text
        self.robots_parsers = {}  # domain -> RobotFileParser
        
        # Regex to filter out non-informative, utility, or duplicate sections
        self.blacklist_patterns = re.compile(
            r'/(login|signin|signup|register|logout|terms|privacy|legal|policy|disclaimer|cookie|404|checkout|cart|basket|billing|my-account|admin|auth|subscribe|support|help|faq|download|feed|rss|wp-admin|wp-content|assets|images|img|css|js|static|uploads|pdf|jpg|png|gif|svg|zip|tar|gz|mp3|mp4|avi|mov|wmv|wav)/?',
            re.IGNORECASE
        )

    def normalize_url(self, url: str) -> str:
        """Normalize URL by stripping fragments and query parameters, and trailing slashes."""
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        path = parsed.path
        if path.endswith('/'):
            path = path[:-1]
        return urlunparse((scheme, netloc, path, '', '', ''))

    async def get_robots_parser(self, client: httpx.AsyncClient, domain: str) -> RobotFileParser:
        """Fetch and cache robots.txt for a domain."""
        if domain in self.robots_parsers:
            return self.robots_parsers[domain]
        
        rp = RobotFileParser()
        robots_url = f"https://{domain}/robots.txt"
        try:
            response = await client.get(robots_url, timeout=5.0)
            if response.status_code == 200:
                rp.parse(response.text.splitlines())
            else:
                rp.allow_all = True
        except Exception as e:
            logger.warning(f"Failed to fetch robots.txt for {domain}: {str(e)}")
            rp.allow_all = True
        
        self.robots_parsers[domain] = rp
        return rp

    async def is_allowed(self, client: httpx.AsyncClient, url: str) -> bool:
        """Check if URL is allowed to be crawled by robots.txt."""
        parsed = urlparse(url)
        domain = parsed.netloc
        rp = await self.get_robots_parser(client, domain)
        try:
            return rp.can_fetch("*", url)
        except Exception:
            return True

    def should_crawl(self, url: str, base_domain: str) -> bool:
        """Determine if a URL should be crawled based on domain and blacklist."""
        parsed = urlparse(url)
        # Domain comparison ignoring 'www.'
        p_netloc = parsed.netloc.lower().replace("www.", "")
        b_netloc = base_domain.lower().replace("www.", "")
        if p_netloc != b_netloc:
            return False
        
        # Check blacklist patterns
        if self.blacklist_patterns.search(parsed.path):
            return False
            
        return True

    def extract_clean_text(self, html_content: str) -> str:
        """Extract meaningful text from HTML, stripping boilerplate (scripts, styles, navs, footers)."""
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Remove unwanted tags
        for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "iframe"]):
            element.decompose()
            
        # Extract text
        text = soup.get_text(separator=' ')
        
        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        clean_text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return clean_text

    async def crawl_page(self, client: httpx.AsyncClient, url: str, current_depth: int, base_domain: str, semaphore: asyncio.Semaphore, queue: asyncio.Queue):
        """Crawl a single page, extract text, discover links and add them to the queue."""
        normalized_url = self.normalize_url(url)
        if normalized_url in self.visited_urls or len(self.visited_urls) >= self.max_pages:
            return

        self.visited_urls.add(normalized_url)
        
        # Check robots.txt
        if not await self.is_allowed(client, url):
            logger.info(f"Skipping {url} as disallowed by robots.txt")
            return

        logger.info(f"Crawling URL: {url} at depth {current_depth}")
        
        async with semaphore:
            try:
                # Rate limit throttle
                await asyncio.sleep(self.rate_limit_delay)
                response = await client.get(url, timeout=10.0, follow_redirects=True, verify=False)
                
                if response.status_code != 200:
                    logger.warning(f"Failed to crawl {url}: HTTP {response.status_code}")
                    return
                
                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type:
                    return

                html = response.text
                clean_text = self.extract_clean_text(html)
                self.crawled_data[normalized_url] = clean_text

                # Discover and push sub-links if depth limits allow
                if current_depth < self.max_depth:
                    soup = BeautifulSoup(html, 'html.parser')
                    links = []
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        full_url = urljoin(url, href)
                        norm_full_url = self.normalize_url(full_url)
                        if self.should_crawl(norm_full_url, base_domain) and norm_full_url not in self.visited_urls:
                            links.append((norm_full_url, current_depth + 1))
                    
                    for link_url, depth in set(links):
                        await queue.put((link_url, depth))
                        
            except Exception as e:
                logger.error(f"Error crawling {url}: {str(e)}")

    async def crawl(self, start_url: str) -> dict:
        """Crawl the website recursively starting from start_url."""
        self.visited_urls.clear()
        self.crawled_data.clear()
        
        parsed_start = urlparse(start_url)
        if not parsed_start.scheme:
            start_url = "https://" + start_url
            parsed_start = urlparse(start_url)
        
        base_domain = parsed_start.netloc
        
        queue = asyncio.Queue()
        await queue.put((start_url, 0))
        
        semaphore = asyncio.Semaphore(self.concurrency)
        
        headers = {
            "User-Agent": "CompanyResearchAssistant/1.0 (+https://github.com/company-research-assistant)"
        }
        
        async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False) as client:
            active_tasks = []
            
            while not queue.empty() or active_tasks:
                active_tasks = [t for t in active_tasks if not t.done()]
                
                while not queue.empty() and len(active_tasks) < self.concurrency:
                    url, depth = await queue.get()
                    if url not in self.visited_urls and len(self.visited_urls) < self.max_pages:
                        task = asyncio.create_task(
                            self.crawl_page(client, url, depth, base_domain, semaphore, queue)
                        )
                        active_tasks.append(task)
                        
                await asyncio.sleep(0.05)
                
        return self.crawled_data
