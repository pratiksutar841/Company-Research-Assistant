import unittest
from datetime import datetime

from app.crawler.crawler import WebCrawler
from app.pdf.generator import PDFGenerator
from app.schemas.research import ResearchReport, CompanyOverview, Competitor
from app.services.research_manager import ResearchManager

class TestCompanyResearchAssistant(unittest.TestCase):
    def setUp(self):
        self.crawler = WebCrawler()
        self.manager = ResearchManager()

    def test_crawler_url_normalization(self):
        """Verify crawler normalizes trailing slashes, fragments, and queries."""
        url_1 = "https://stripe.com/"
        url_2 = "https://stripe.com"
        url_3 = "HTTPS://STRIPE.COM/about?ref=share#contact"
        
        self.assertEqual(self.crawler.normalize_url(url_1), "https://stripe.com")
        self.assertEqual(self.crawler.normalize_url(url_2), "https://stripe.com")
        self.assertEqual(self.crawler.normalize_url(url_3), "https://stripe.com/about")

    def test_crawler_should_crawl_guard(self):
        """Verify crawler ignores out-of-domain and blacklisted pages."""
        base_domain = "stripe.com"
        
        # Allowed page
        self.assertTrue(self.crawler.should_crawl("https://stripe.com/pricing", base_domain))
        self.assertTrue(self.crawler.should_crawl("https://www.stripe.com/about", base_domain))
        
        # External domain
        self.assertFalse(self.crawler.should_crawl("https://google.com", base_domain))
        self.assertFalse(self.crawler.should_crawl("https://linkedin.com/company/stripe", base_domain))
        
        # Blacklisted utility/auth links
        self.assertFalse(self.crawler.should_crawl("https://stripe.com/login", base_domain))
        self.assertFalse(self.crawler.should_crawl("https://stripe.com/privacy-policy", base_domain))
        self.assertFalse(self.crawler.should_crawl("https://stripe.com/wp-admin/index.php", base_domain))

    def test_competitor_parsing(self):
        """Verify competitor JSON extraction and fallback handlers."""
        raw_ai_text = """
# Report Title
Some markdown sections...

===COMPETITORS_JSON===
[
  {
    "name": "Adyen",
    "website": "https://adyen.com",
    "reason": "Direct global competitor in card-acquiring services.",
    "industry": "Fintech / Payments",
    "products": "Acquiring, Issuing, POS",
    "country": "Netherlands"
  }
]
===END_COMPETITORS_JSON===
"""
        fallback = [Competitor(
            name="Fallback", website="https://", reason="None", industry="None", products="None", country="US"
        )]
        
        clean_markdown, competitors = self.manager._extract_competitors_from_report(raw_ai_text, fallback)
        
        self.assertEqual(len(competitors), 1)
        self.assertEqual(competitors[0].name, "Adyen")
        self.assertEqual(competitors[0].website, "https://adyen.com")
        self.assertNotIn("===COMPETITORS_JSON===", clean_markdown)

    def test_pdf_compilation(self):
        """Verify the PDF generator compiles flowables into binary data successfully."""
        overview = CompanyOverview(
            name="Test Company",
            website="https://test.com",
            hq="San Francisco, CA",
            address="123 Market St",
            phone="123-456-7890",
            email="info@test.com",
            founders="Founder A, Founder B",
            linkedin="https://linkedin.com/company/test",
            technologies="React, FastAPI",
            funding="$10M Series A",
            recent_news=["Test News Item 1"]
        )
        
        report = ResearchReport(
            company_info=overview,
            markdown_report="## Executive Summary\nTest summary details.\n\n## Products\n- Product A\n- Product B",
            competitors=[
                Competitor(
                    name="Competitor 1",
                    website="https://comp.com",
                    reason="Alternative tool",
                    industry="Software",
                    products="SaaS platform",
                    country="US"
                )
            ],
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        pdf_bytes = PDFGenerator.generate_report_pdf(report, "Test Applicant", "applicant@test.com")
        
        # Verify non-empty byte outputs
        self.assertIsNotNone(pdf_bytes)
        self.assertTrue(len(pdf_bytes) > 0)
        self.assertEqual(pdf_bytes[:4], b'%PDF')  # PDF signature check

if __name__ == '__main__':
    unittest.main()
