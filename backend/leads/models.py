import uuid
from django.db import models


class Lead(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField()
    service = models.CharField(max_length=30)
    description = models.TextField(blank=True, max_length=2000)
    willing_to_pay = models.BooleanField(default=False)
    consent_version = models.CharField(max_length=16, default='2026-11-v1')
    delete_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
