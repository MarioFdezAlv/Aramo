from datetime import timedelta
import hashlib
import hmac
import time

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.throttling import BaseThrottle

from .models import RateBucket


def consume(request, scope, limit, period):
    ip = request.META.get('HTTP_X_CLIENT_IP') if settings.TRUST_PROXY else request.META.get('REMOTE_ADDR')
    window = int(time.time()) // period
    digest = hmac.new(settings.SECRET_KEY.encode(), f'{scope}:{window}:{ip}'.encode(), hashlib.sha256).hexdigest()
    with transaction.atomic():
        bucket, _ = RateBucket.objects.select_for_update().get_or_create(
            key=f'{scope}:{digest}', defaults={'expires_at': timezone.now() + timedelta(seconds=period * 2)})
        if bucket.count >= limit:
            return False
        bucket.count += 1
        bucket.save(update_fields=['count'])
    return True


class ReadThrottle(BaseThrottle):
    def allow_request(self, request, view):
        return consume(request, 'api', 300, 60)

    def wait(self):
        return 60
