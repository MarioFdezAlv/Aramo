from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.conf import settings
from rest_framework.decorators import api_view
from rest_framework.response import Response
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, Spacer, PageBreak, KeepTogether
from reportlab.lib.pagesizes import A4

from audits.views import available_audit
from .offers import catalogue, LANGUAGES
from .document import ReportDocument, contents_table, score_cards
from .localization import localize_finding


FONT_DIR = Path(__file__).parent / 'fonts'
pdfmetrics.registerFont(TTFont('AramoBrand', str(FONT_DIR / 'PeachyRebelsRegular-wo8g9.ttf')))
pdfmetrics.registerFont(TTFont('AramoHeading', str(FONT_DIR / 'InterBold.ttf')))
pdfmetrics.registerFont(TTFont('AramoBody', str(FONT_DIR / 'Inter.ttf')))


def page_chrome(canvas, doc):
    """Brand identity on every page; light paper keeps long reports printable."""
    width, height = doc.pagesize
    canvas.saveState()
    # White paper, restrained brand colours, same typography and right overhang as the web.
    canvas.setFillColor(colors.HexColor('#c48b9d'))
    cover = doc.page == 1
    size = 58 if cover else 39
    baseline = height - (78 if cover else 46)
    brand = canvas.beginText(40, baseline)
    brand.setFont('AramoBrand', size)
    brand.setCharSpace(size * .01)
    brand.textOut('Aramo')
    canvas.drawText(brand)
    brand_width = pdfmetrics.stringWidth('Aramo', 'AramoBrand', size) + 4 * size * .01
    origin = "fecho n’Asturies"
    stamp_size = 13 if cover else 9
    tracking = stamp_size * .08
    origin_width = pdfmetrics.stringWidth(origin, 'AramoBrand', stamp_size) + (len(origin) - 1) * tracking
    canvas.setFillColor(colors.HexColor('#bcb0b6'))
    stamp = canvas.beginText(40 + brand_width + 18 - origin_width, baseline - (24 if cover else 16))
    stamp.setFont('AramoBrand', stamp_size)
    stamp.setCharSpace(tracking)
    stamp.textOut(origin)
    canvas.drawText(stamp)
    canvas.setStrokeColor(colors.HexColor('#e5d7de'))
    canvas.setLineWidth(.6)
    if not cover:
        canvas.line(40, height - 82, width - 40, height - 82)
    else:
        # Minimal network motif: vector artwork, no external assets or heavy ink areas.
        canvas.setStrokeColor(colors.HexColor('#e5d7de'))
        canvas.circle(width - 82, height - 78, 28, stroke=1, fill=0)
        canvas.circle(width - 82, height - 78, 16, stroke=1, fill=0)
        canvas.line(width - 110, height - 78, width - 54, height - 78)
        canvas.line(width - 82, height - 106, width - 82, height - 50)
    canvas.setStrokeColor(colors.HexColor('#e5d7de'))
    canvas.setLineWidth(.5)
    canvas.line(40, 35, width - 40, 35)
    canvas.setFillColor(colors.HexColor('#70283f'))
    canvas.setFont('Helvetica', 9)
    canvas.drawString(40, 22, 'ARAMO  /  DNS · EMAIL · TLS · HTTP')
    canvas.drawRightString(width - 40, 22, str(doc.page))
    canvas.restoreState()


def pdf_language(requested):
    normalized = str(requested).strip().lower().replace('_', '-').split('-')[0]
    return normalized if normalized in LANGUAGES else 'en'


@api_view(['GET'])
def pdf(request, id):
    audit = available_audit(id)
    if audit.state != 'completed':
        return Response({'detail': 'El informe todavía no está disponible.'}, status=409)
    language = pdf_language(request.GET.get('lang', 'es'))
    offer_catalogue = catalogue(language)
    labels = offer_catalogue['report_labels']
    output = BytesIO()
    styles = getSampleStyleSheet()
    styles['Title'].textColor = colors.HexColor('#70283f')
    for key in ('Title', 'Heading1', 'Heading2'):
        styles[key].fontName = 'AramoHeading'
        styles[key].textColor = colors.HexColor('#70283f')
    styles['BodyText'].fontName = 'AramoBody'
    styles['BodyText'].fontSize = 10
    styles['BodyText'].leading = 14
    styles['BodyText'].textColor = colors.HexColor('#302a31')
    styles['Heading2'].spaceBefore = 14
    styles['Heading2'].borderPadding = 7
    styles['Heading2'].fontSize = 12
    styles['Heading2'].leading = 17
    styles['Heading2'].keepWithNext = True
    styles['Title'].fontSize = 23
    styles['Title'].leading = 29
    styles['Title'].alignment = 0
    styles['Heading1'].fontSize = 16
    styles['Heading1'].leading = 22
    styles['Heading2'].backColor = colors.HexColor('#f2e8ed')
    styles.add(ParagraphStyle('CoverTitle', parent=styles['Title'], fontSize=34, leading=40,
                              spaceAfter=12, keepWithNext=True))
    styles.add(ParagraphStyle('CoverLabel', parent=styles['BodyText'], fontSize=9, leading=14,
                              textColor=colors.HexColor('#75616b')))
    styles.add(ParagraphStyle('CoverMetric', parent=styles['Heading1'], fontSize=25, leading=32))
    styles.add(ParagraphStyle('CoverSubtitle', parent=styles['BodyText'], fontSize=13, leading=20))
    story = []
    heading_count = 0

    def paragraph(text, style='BodyText'):
        # Escape target-controlled evidence: PDF markup must not interpret remote HTML.
        story.append(Paragraph(escape(str(text)).replace('\n', '<br/>'), styles[style]))
        story.append(Spacer(1, 5))

    def heading(text, level=0):
        nonlocal heading_count
        heading_count += 1
        item = Paragraph(escape(str(text)), styles['Heading1' if level == 0 else 'Heading2'])
        item.toc_entry = (level, str(text), f'section-{heading_count}')
        story.extend([item, Spacer(1, 8)])

    story.append(Spacer(1, 74))
    paragraph(labels['cover_eyebrow'], 'CoverLabel')
    paragraph(labels['report'], 'CoverTitle')
    paragraph(labels['cover_subtitle'], 'CoverSubtitle')
    story.append(Spacer(1, 24))
    paragraph(audit.domain, 'Heading1')
    paragraph(f"{labels['date']}: {audit.created_at:%Y-%m-%d %H:%M UTC}", 'CoverLabel')
    story.append(Spacer(1, 25))
    story.append(score_cards(audit, labels, styles, A4[0] - 92))
    story.append(Spacer(1, 34))
    paragraph(labels['disclaimer'])
    story.append(PageBreak())
    paragraph(labels['contents'], 'Title')
    paragraph(labels['contents_hint'])
    story.append(contents_table(styles))
    story.append(PageBreak())
    paragraph(labels['results'], 'Title')
    grouped = {}
    for original in audit.findings:
        grouped.setdefault(original.get('category', 'other'), []).append(original)
    if not grouped:
        heading(labels['results'])
        paragraph(labels['no_findings'])
    for category, findings in grouped.items():
        heading(labels.get(f'{category}_section', labels['results']))
        for original in findings:
            start = len(story)
            finding = localize_finding(original, language, labels=True)
            if language == 'es':
                finding['category'] = {'email': 'Correo', 'dns': 'DNS', 'tls': 'TLS', 'http': 'HTTP'}.get(
                    finding['category'], finding['category'])
            heading(f"{finding['name']} · {finding['status']}", 1)
            for key in ('category', 'severity', 'evidence', 'explanation', 'consequences', 'recommendation'):
                paragraph(f"{labels[key]}: {finding[key]}")
            paragraph(labels['docs'] + ': ' + ', '.join(finding['docs']))
            story[start:] = [KeepTogether(story[start:])]
    story.append(PageBreak())
    if not settings.PUBLIC_SITE:
        offers = offer_catalogue
        heading(offers['title'])
        paragraph(offers['notice'])
        for offer in offers['offers']:
            heading(f"{offer['title']} · {offer['price']}", 1)
            paragraph(offer['scope'])
        paragraph(offers['terms'])
    if settings.PUBLIC_SITE:
        site = settings.PUBLIC_SITE
        heading(labels['professional'])
        paragraph(labels['free'])
        if language != 'es':
            paragraph(labels['commercial_original'])
        for offer in site['offers']:
            heading(f"{offer['title']} · {offer['price']}", 1)
            paragraph(offer['scope'])
        paragraph(f"{labels['contact']}: {site['owner']} · {site['email']} · {site['origin']}")
        paragraph(f"{labels['source']}: {site['repository']}")
    document = ReportDocument(output, page_chrome, pagesize=A4,
                              title=labels['report'] + ' · Aramo', author='Aramo',
                              leftMargin=40, rightMargin=40, topMargin=110, bottomMargin=52)
    document.multiBuild(story)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="informe-{audit.domain}.pdf"'
    response['Content-Language'] = language
    return response
