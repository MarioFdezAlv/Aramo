import uuid
from django.db import models


class Lead(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField('Correo')
    service = models.CharField('Tipo de ayuda', max_length=30)
    description = models.TextField('Qué necesita', blank=True, max_length=2000)
    willing_to_pay = models.BooleanField('Le interesaría pagar', default=False)
    consent_version = models.CharField('Versión del consentimiento', max_length=16, default='2026-11-v1')
    delete_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField('Fecha de solicitud', auto_now_add=True)

    class Meta:
        verbose_name = "solicitud de interés"
        verbose_name_plural = "solicitudes de interés"
