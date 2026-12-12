"""Regenerates the fictional Apex Financial Q4 2025 sample report (requires reportlab)."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parent / "Apex_Financial_Q4_2025_Report.pdf"

doc = SimpleDocTemplate(str(OUT), pagesize=letter, title="Apex Financial Q4 2025 Report")
styles = getSampleStyleSheet()
title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], textColor=colors.HexColor("#1e3a8a"))
h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], textColor=colors.HexColor("#1d4ed8"))
body = styles["BodyText"]

story = [
    Paragraph("Apex Financial Holdings Corp.", title_style),
    Paragraph("Q4 2025 Quarterly Financial Results &amp; Management Discussion", h2_style),
    Spacer(1, 12),
    Paragraph("Executive Summary &amp; Highlights", h2_style),
    Paragraph(
        "Apex Financial Holdings Corp. delivered strong operating performance in Q4 2025 driven by "
        "enterprise analytics adoption and resilient institutional demand. Total Revenue: $482.5 million "
        "(+14.2% YoY), exceeding prior management guidance of $465.0 million.",
        body,
    ),
    Spacer(1, 8),
    Paragraph(
        "Profitability expanded meaningfully across core segments. Net Income: $74.2 million (+18.6% YoY), "
        "while Adjusted EBITDA: $131.8 million (+16.4% YoY). Diluted EPS: $1.84 (+19.5% YoY) compared to "
        "$1.54 in Q4 2024.",
        body,
    ),
    Spacer(1, 14),
    Table(
        [
            ["Key Performance Metric", "Q4 2025", "Q4 2024", "YoY Change"],
            ["Total Revenue", "$482.5 million", "$422.5 million", "+14.2%"],
            ["Net Income", "$74.2 million", "$62.6 million", "+18.6%"],
            ["Adjusted EBITDA", "$131.8 million", "$113.2 million", "+16.4%"],
            ["Diluted EPS", "$1.84", "$1.54", "+19.5%"],
        ],
        style=TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        ),
    ),
    PageBreak(),
    Paragraph("Income Statement &amp; Cash Flow Summary", h2_style),
    Spacer(1, 8),
    Paragraph(
        "Gross Margin: 64.8% (+140 bps YoY), supported by cloud infrastructure optimization and higher "
        "software subscription mix. Operating expenses were disciplined at $218.4 million, reflecting "
        "targeted investments in AI automation platforms.",
        body,
    ),
    Spacer(1, 8),
    Paragraph(
        "Cash generation remained a highlight of the quarter. Operating Cash Flow: $112.4 million (+21.0% YoY), "
        "and Free Cash Flow: $94.6 million (+23.5% YoY), representing a 19.6% free cash flow margin.",
        body,
    ),
    PageBreak(),
    Paragraph("Balance Sheet, Liquidity &amp; FY 2026 Outlook", h2_style),
    Spacer(1, 8),
    Paragraph(
        "Apex Financial Holdings Corp. closed Q4 2025 with a conservative balance sheet. Cash and Cash Equivalents: "
        "$340.0 million, while Total Debt: $215.0 million (-8.5% YoY), maintaining a net cash position of $125.0 million.",
        body,
    ),
    Spacer(1, 8),
    Paragraph(
        "Risk Factors &amp; Guidance: Management expects FY 2026 revenue growth between 12% and 15%, while monitoring "
        "interest rate volatility, regulatory compliance timelines, and enterprise procurement cycles.",
        body,
    ),
]
doc.build(story)
print(f"Wrote {OUT}")
