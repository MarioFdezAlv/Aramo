"""ReportLab's multi-pass TOC: final pages and PDF destinations, never estimated numbers."""
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents


class ReportDocument(BaseDocTemplate):
    def __init__(self, output, page_chrome, **kwargs):
        super().__init__(output, **kwargs)
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id='body')
        self.addPageTemplates(PageTemplate(id='report', frames=[frame], onPage=page_chrome))

    def afterFlowable(self, flowable):
        entry = getattr(flowable, 'toc_entry', None)
        if entry:
            level, title, key = entry
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(title, key, level, closed=False)
            self.notify('TOCEntry', (level, escape(title), self.page, key))


def contents_table(styles):
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle('TOCSection', parent=styles['BodyText'], fontName='AramoHeading',
                       fontSize=11, leading=17, spaceBefore=12, rightIndent=32,
                       textColor=colors.HexColor('#70283f')),
        ParagraphStyle('TOCFinding', parent=styles['BodyText'], fontSize=9, leading=14,
                       leftIndent=12, rightIndent=32, spaceBefore=4),
    ]
    toc.dotsMinLevel = 0
    return toc


def score_cards(audit, labels, styles, width):
    """Quiet, print-friendly cards without implying that an unassessed score is zero."""
    def cell(label, value):
        return [Paragraph(escape(label), styles['CoverLabel']),
                Paragraph(escape(value), styles['CoverMetric'])]
    score = audit.score.get('value')
    coverage = audit.score.get('coverage')
    data = [[cell(labels['score'], '—' if score is None else f'{score} / 100'),
             cell(labels['coverage'], '—' if coverage is None else f'{coverage}%')]]
    table = Table(data, colWidths=[width / 2] * 2)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#faf6f8')),
        ('BOX', (0, 0), (-1, -1), .6, colors.HexColor('#e5d7de')),
        ('LINEBEFORE', (1, 0), (1, 0), .6, colors.HexColor('#e5d7de')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 18),
        ('RIGHTPADDING', (0, 0), (-1, -1), 18),
        ('TOPPADDING', (0, 0), (-1, -1), 16),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 14),
    ]))
    return table
