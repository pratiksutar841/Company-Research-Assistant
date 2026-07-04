import io
import re
import html
from datetime import datetime
from typing import List, Dict, Any

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
)
from reportlab.pdfgen import canvas

from ..schemas.research import ResearchReport, Competitor

class NumberedCanvas(canvas.Canvas):
    """A canvas that enables running headers and footers with a two-pass Page X of Y page numbering."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        
        # Don't draw headers/footers on the cover page
        if self._pageNumber == 1:
            # Draw decorative border/elements for cover page
            self.setFillColor(colors.HexColor("#0F172A"))  # Slate 900
            self.rect(0, 770, 612, 22, fill=True, stroke=False)
            self.rect(0, 0, 612, 15, fill=True, stroke=False)
            self.restoreState()
            return

        # Running Header
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#1E293B"))  # Slate 800
        self.drawString(54, 752, "AI COMPANY RESEARCH REPORT")
        
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))  # Slate 500
        self.drawRightString(558, 752, datetime.now().strftime("%B %d, %Y"))
        
        # Header separator line
        self.setStrokeColor(colors.HexColor("#E2E8F0"))  # Slate 200
        self.setLineWidth(0.5)
        self.line(54, 745, 558, 745)
        
        # Running Footer
        self.line(54, 52, 558, 52)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(54, 38, "CONFIDENTIAL - PREPARED BY RESEARCH ASSISTANT")
        
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 38, page_text)
        
        self.restoreState()

class PDFGenerator:
    @staticmethod
    def _clean_markdown_text(text: str) -> str:
        """Escape XML entities and convert basic markdown markup to ReportLab HTML-like tags."""
        # First XML-escape the string
        escaped = html.escape(text)
        
        # Unescape markdown transformations
        # Bold **text** -> <b>text</b>
        escaped = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', escaped)
        # Italic *text* -> <i>text</i>
        escaped = re.sub(r'\*(.*?)\*', r'<i>\1</i>', escaped)
        # Inline Code `code` -> <font name="Courier" color="#B45309">code</font>
        escaped = re.sub(r'`(.*?)`', r'<font name="Courier" color="#B45309">\1</font>', escaped)
        
        return escaped

    @staticmethod
    def _parse_markdown_to_flowables(markdown_content: str, styles: Any) -> List[Any]:
        """Convert a markdown document into a list of ReportLab Flowables."""
        flowables = []
        blocks = markdown_content.split("\n\n")
        
        in_bullet_list = False
        
        for block in blocks:
            block = block.strip()
            if not block:
                continue

            # Section Headers
            if block.startswith("### "):
                in_bullet_list = False
                title = block.replace("### ", "").strip()
                flowables.append(Paragraph(PDFGenerator._clean_markdown_text(title), styles["Heading3"]))
                flowables.append(Spacer(1, 4))
            elif block.startswith("## "):
                in_bullet_list = False
                title = block.replace("## ", "").strip()
                flowables.append(Paragraph(PDFGenerator._clean_markdown_text(title), styles["Heading2"]))
                flowables.append(Spacer(1, 6))
            elif block.startswith("# "):
                in_bullet_list = False
                title = block.replace("# ", "").strip()
                flowables.append(Paragraph(PDFGenerator._clean_markdown_text(title), styles["Heading1"]))
                flowables.append(Spacer(1, 8))
            
            # Bullet list items
            elif block.startswith("- ") or block.startswith("* "):
                in_bullet_list = True
                lines = block.split("\n")
                for line in lines:
                    item_text = re.sub(r'^[-*]\s+', '', line).strip()
                    if item_text:
                        flowables.append(Paragraph(f"&bull; {PDFGenerator._clean_markdown_text(item_text)}", styles["BulletItem"]))
                flowables.append(Spacer(1, 4))
                
            # Numbered Lists (fallback to standard paragraph text or formatted list)
            elif re.match(r'^\d+\.\s+', block):
                in_bullet_list = False
                lines = block.split("\n")
                for line in lines:
                    item_text = re.sub(r'^\d+\.\s+', '', line).strip()
                    if item_text:
                        flowables.append(Paragraph(f"&nbsp;&nbsp;{PDFGenerator._clean_markdown_text(line)}", styles["NormalText"]))
                flowables.append(Spacer(1, 6))
                
            # Regular paragraphs
            else:
                in_bullet_list = False
                # If paragraph text itself has internal newlines, join them with spaces
                p_text = " ".join(line.strip() for line in block.split("\n"))
                flowables.append(Paragraph(PDFGenerator._clean_markdown_text(p_text), styles["NormalText"]))
                flowables.append(Spacer(1, 8))
                
        return flowables

    @classmethod
    def generate_report_pdf(cls, report: ResearchReport, applicant_name: str, applicant_email: str) -> bytes:
        buffer = io.BytesIO()
        
        # Create Document Template (letter size, 54pt/0.75in margins)
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=54,
            rightMargin=54,
            topMargin=72,
            bottomMargin=72
        )
        
        # Styles Sheet
        styles = getSampleStyleSheet()
        
        # Custom styles definition
        custom_styles = {
            "CoverTitle": ParagraphStyle(
                "CoverTitle",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=32,
                leading=38,
                textColor=colors.HexColor("#0F172A"),
                spaceAfter=15
            ),
            "CoverSubtitle": ParagraphStyle(
                "CoverSubtitle",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=18,
                leading=22,
                textColor=colors.HexColor("#2563EB"),
                spaceAfter=120
            ),
            "CoverMeta": ParagraphStyle(
                "CoverMeta",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#475569")
            ),
            "Heading1": ParagraphStyle(
                "CustomH1",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=22,
                leading=26,
                textColor=colors.HexColor("#0F172A"),
                spaceBefore=18,
                spaceAfter=10,
                keepWithNext=True
            ),
            "Heading2": ParagraphStyle(
                "CustomH2",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=14,
                leading=18,
                textColor=colors.HexColor("#1E293B"),
                spaceBefore=14,
                spaceAfter=8,
                keepWithNext=True
            ),
            "Heading3": ParagraphStyle(
                "CustomH3",
                parent=styles["Heading3"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#0F172A"),
                spaceBefore=10,
                spaceAfter=4,
                keepWithNext=True
            ),
            "NormalText": ParagraphStyle(
                "CustomBody",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#334155"),
                spaceAfter=8
            ),
            "BulletItem": ParagraphStyle(
                "CustomBullet",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=10,
                leading=14,
                textColor=colors.HexColor("#334155"),
                leftIndent=15,
                firstLineIndent=-8,
                spaceAfter=4
            ),
            "TableCell": ParagraphStyle(
                "TableCell",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=9,
                leading=12,
                textColor=colors.HexColor("#334155")
            ),
            "TableHeaderCell": ParagraphStyle(
                "TableHeaderCell",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=9,
                leading=12,
                textColor=colors.HexColor("#FFFFFF")
            )
        }
        
        story = []
        
        # ==========================================
        # 1. COVER PAGE
        # ==========================================
        story.append(Spacer(1, 80))
        story.append(Paragraph("AI Company Research Assistant", custom_styles["CoverSubtitle"]))
        story.append(Paragraph(f"{report.company_info.name.upper()}", custom_styles["CoverTitle"]))
        story.append(Paragraph(f"Website analyzed: {report.company_info.website}", custom_styles["CoverMeta"]))
        story.append(Spacer(1, 20))
        
        # Meta Card Box at bottom of cover page
        meta_data = [
            [Paragraph(f"<b>Prepared By:</b> {applicant_name}", custom_styles["CoverMeta"])],
            [Paragraph(f"<b>Contact Email:</b> {applicant_email}", custom_styles["CoverMeta"])],
            [Paragraph(f"<b>Report Version:</b> 1.0 (Production)", custom_styles["CoverMeta"])],
            [Paragraph(f"<b>Generated:</b> {report.timestamp}", custom_styles["CoverMeta"])]
        ]
        t_meta = Table(meta_data, colWidths=[300])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
            ('PADDING', (0,0), (-1,-1), 12),
            ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
            ('LINELEFT', (0,0), (-1,-1), 3, colors.HexColor("#2563EB")),  # Bold blue left edge
        ]))
        
        story.append(Spacer(1, 150))
        story.append(KeepTogether(t_meta))
        story.append(PageBreak())
        
        # ==========================================
        # 2. EXECUTIVE SUMMARY & BODY ANALYSIS
        # ==========================================
        # Parse output markdown report and append flowables
        body_flowables = cls._parse_markdown_to_flowables(report.markdown_report, custom_styles)
        story.extend(body_flowables)
        
        # ==========================================
        # 3. COMPANY INFORMATION TABLE
        # ==========================================
        story.append(Spacer(1, 15))
        story.append(Paragraph("Company Information Profile", custom_styles["Heading2"]))
        
        info = report.company_info
        table_data = [
            [Paragraph("<b>Attribute</b>", custom_styles["TableHeaderCell"]), Paragraph("<b>Details</b>", custom_styles["TableHeaderCell"])],
            [Paragraph("<b>HQ / Location</b>", custom_styles["TableCell"]), Paragraph(info.hq or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Address</b>", custom_styles["TableCell"]), Paragraph(info.address or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Phone</b>", custom_styles["TableCell"]), Paragraph(info.phone or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Email</b>", custom_styles["TableCell"]), Paragraph(info.email or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Founders</b>", custom_styles["TableCell"]), Paragraph(info.founders or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>LinkedIn Profile</b>", custom_styles["TableCell"]), Paragraph(info.linkedin or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Tech Stack (Serper)</b>", custom_styles["TableCell"]), Paragraph(info.technologies or "Not Found", custom_styles["TableCell"])],
            [Paragraph("<b>Funding / Revenue</b>", custom_styles["TableCell"]), Paragraph(info.funding or "Not Found", custom_styles["TableCell"])],
        ]
        
        info_table = Table(table_data, colWidths=[150, 354])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (1, 0), colors.HexColor("#0F172A")),  # Dark Header
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 15))
        
        # ==========================================
        # 4. COMPETITOR ANALYSIS TABLE
        # ==========================================
        story.append(PageBreak())
        story.append(Paragraph("Competitor Intelligence Analysis", custom_styles["Heading2"]))
        story.append(Paragraph("The following list represents direct and indirect competitors identified through web crawling, Serper.dev, and AI reasoning analysis.", custom_styles["NormalText"]))
        story.append(Spacer(1, 8))
        
        comp_headers = [
            Paragraph("<b>Company Name & Web</b>", custom_styles["TableHeaderCell"]),
            Paragraph("<b>Industry</b>", custom_styles["TableHeaderCell"]),
            Paragraph("<b>Competitor Reason</b>", custom_styles["TableHeaderCell"]),
            Paragraph("<b>Products</b>", custom_styles["TableHeaderCell"])
        ]
        comp_rows = [comp_headers]
        
        for comp in report.competitors:
            comp_rows.append([
                Paragraph(f"<b>{comp.name}</b><br/><font color='#2563EB'>{comp.website}</font><br/>{comp.country}", custom_styles["TableCell"]),
                Paragraph(comp.industry, custom_styles["TableCell"]),
                Paragraph(comp.reason, custom_styles["TableCell"]),
                Paragraph(comp.products, custom_styles["TableCell"])
            ])
            
        comp_table = Table(comp_rows, colWidths=[120, 90, 194, 100])
        comp_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F172A")),  # Dark Header
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        story.append(comp_table)
        story.append(Spacer(1, 15))
        
        # ==========================================
        # 5. REFERENCES
        # ==========================================
        story.append(Paragraph("References & Crawled Pages", custom_styles["Heading2"]))
        story.append(Paragraph("Sources and pages analyzed to generate this report include company-level domain mappings and public Google news indexing resources:", custom_styles["NormalText"]))
        story.append(Spacer(1, 6))
        
        # Add sources from info details
        story.append(Paragraph(f"&bull; Official Domain crawler mapping: {report.company_info.website}", custom_styles["BulletItem"]))
        if report.company_info.linkedin != "Not Found":
            story.append(Paragraph(f"&bull; Public LinkedIn indexing: {report.company_info.linkedin}", custom_styles["BulletItem"]))
        for news in report.company_info.recent_news[:3]:
            # Extract source URL if present
            url_match = re.search(r'\(Source: (https?://.*?)\)', news)
            if url_match:
                story.append(Paragraph(f"&bull; News source reference: {url_match.group(1)}", custom_styles["BulletItem"]))
        
        # Build Document
        doc.build(story, canvasmaker=NumberedCanvas)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
