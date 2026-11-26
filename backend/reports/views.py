from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.conf import settings
from rest_framework.decorators import api_view
from rest_framework.response import Response
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from audits.views import available_audit


@api_view(['GET'])
def pdf(request, id):
    audit = available_audit(id)
    if audit.state != 'completed':
        return Response({'detail': 'El informe todavía no está disponible.'}, status=409)
    output = BytesIO()
    styles = getSampleStyleSheet()
    styles['Title'].textColor = colors.HexColor('#70283f')
    story = [Paragraph('Aramo · Informe de seguridad', styles['Title'])]

    def paragraph(text, style='BodyText'):
        # Escape target-controlled evidence: PDF markup must not interpret remote HTML.
        story.append(Paragraph(escape(str(text)).replace('\n', '<br/>'), styles[style]))
        story.append(Spacer(1, 8))

    paragraph(audit.domain, 'Heading1')
    paragraph(f"Fecha: {audit.created_at:%Y-%m-%d %H:%M UTC}. Puntuación: {audit.score.get('value')} / 100. Cobertura: {audit.score.get('coverage')}%.")
    paragraph('Resultado orientativo, no una garantía de seguridad. Solo refleja las comprobaciones realizadas. No incluye pruebas intrusivas ni una auditoría completa.')
    for finding in audit.findings:
        paragraph(f"{finding['name']} · {finding['status']}", 'Heading2')
        for label, key in [('Categoría', 'category'), ('Gravedad', 'severity'), ('Evidencia', 'evidence'),
                           ('Explicación', 'explanation'), ('Consecuencias', 'consequences'),
                           ('Recomendación', 'recommendation')]:
            paragraph(f"{label}: {finding[key]}")
        paragraph('Documentación: ' + ', '.join(finding['docs']))
    if settings.PUBLIC_SITE:
        site = settings.PUBLIC_SITE
        paragraph('Asistencia profesional opcional', 'Heading1')
        paragraph('El análisis y este PDF son gratuitos. No necesitas contratar ningún servicio para usar Aramo.')
        for offer in site['offers']:
            paragraph(f"{offer['title']} · {offer['price']}", 'Heading2')
            paragraph(offer['scope'])
        paragraph(f"Contacto: {site['owner']} · {site['email']} · {site['origin']}")
        paragraph(f"Código fuente: {site['repository']}")
    SimpleDocTemplate(output, title='Informe de seguridad · Aramo', author='Aramo',
                      leftMargin=40, rightMargin=40).build(story)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="informe-{audit.domain}.pdf"'
    return response
