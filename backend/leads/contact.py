"""Bounded contact mail: no visitor-controlled recipient or sender, no stored lead."""
import logging
import smtplib

from django.conf import settings
from django.core.mail import EmailMessage
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import Throttled
from rest_framework.response import Response

from audits.throttle import consume

logger = logging.getLogger(__name__)


class ContactSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    message = serializers.CharField(min_length=10, max_length=2000)
    consent = serializers.BooleanField()

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError('Debes aceptar la política de privacidad.')
        return value


@api_view(['POST'])
def contact(request):
    if not consume(request, 'contact', 3, 3600):
        raise Throttled(wait=3600)
    data = ContactSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    if not settings.CONTACT_ENABLED:
        return Response({'detail': 'El envío de consultas todavía no está disponible.'}, status=503)
    values = data.validated_data
    mail = EmailMessage(
        subject='Aramo · Solicitud de asistencia',
        body=values['message'],
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[settings.CONTACT_TO_EMAIL],
        reply_to=[values['email']],
    )
    try:
        if mail.send(fail_silently=False) != 1:
            raise OSError('Mail not accepted')
    except (OSError, smtplib.SMTPException):
        # Never log message, address, SMTP credentials or remote exception text.
        logger.warning('Contact delivery failed')
        return Response({'detail': 'No se pudo enviar la consulta. Inténtalo más tarde.'}, status=503)
    return Response({'detail': 'Consulta aceptada por el servidor de correo.'}, status=202)
