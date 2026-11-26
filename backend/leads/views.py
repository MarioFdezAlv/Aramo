import hashlib
import secrets
from django.conf import settings

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import Throttled
from rest_framework.response import Response

from audits.throttle import consume
from monitoring.service import record
from .models import Lead

SERVICES = ['correo', 'spf', 'dkim', 'dmarc', 'tls', 'dns', 'cabeceras', 'integral']


class LeadSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    service = serializers.ChoiceField(choices=SERVICES)
    consent = serializers.BooleanField()

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError('Se necesita consentimiento explícito.')
        return value


@api_view(['POST'])
def create(request):
    if settings.PUBLIC_SITE:
        return Response({'detail': 'Contacta directamente mediante el correo publicado en la web.'}, status=410)
    data = LeadSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    if not consume(request, 'lead', 3, 3600):
        raise Throttled(wait=3600)
    token = secrets.token_urlsafe(32)
    Lead.objects.create(email=data.validated_data['email'], service=data.validated_data['service'],
                        delete_hash=hashlib.sha256(token.encode()).hexdigest())
    record('interest.' + data.validated_data['service'])
    return Response({'delete_token': token,
        'detail': 'Interés registrado. El servicio profesional todavía no está disponible. Conserva el código de eliminación.'}, status=201)


@api_view(['POST'])
def remove(request):
    token = request.data.get('token', '')
    if not isinstance(token, str) or not 20 <= len(token) <= 128:
        return Response({'detail': 'Código no válido.'}, status=400)
    lead = get_object_or_404(Lead, delete_hash=hashlib.sha256(token.encode()).hexdigest())
    lead.delete()
    return Response(status=204)
