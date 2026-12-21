from datetime import timedelta

from django.http import JsonResponse
from django.db import transaction
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view
from rest_framework.exceptions import Throttled
from rest_framework.response import Response

from monitoring.service import record
from .models import Audit, Gate
from .serializers import StartSerializer, AuditSerializer
from .throttle import consume
from .queue import QueueFull, assign_slot, claim_admission_slot


@require_GET
def csrf(request):
    return JsonResponse({'csrfToken': get_token(request)})


@require_GET
def health(request):
    # DB readiness; never return database or configuration details.
    try:
        Gate.objects.get(pk=1)
        return JsonResponse({'status': 'ok'})
    except Exception:
        return JsonResponse({'status': 'unavailable'}, status=503)


@api_view(['POST'])
def start(request):
    data = StartSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    if not consume(request, 'audit', 5, 3600):
        raise Throttled(wait=3600, detail='Límite de cinco auditorías por hora alcanzado.')
    now = timezone.now()
    try:
        with transaction.atomic():
            cached = Audit.objects.filter(**data.validated_data, state='completed',
                cached=False, finished_at__gte=now - timedelta(minutes=15)).order_by('-finished_at').first()
            slot = None if cached else claim_admission_slot()
            audit = Audit.objects.create(**data.validated_data)
            if slot is not None:
                assign_slot(slot, audit)
            if cached:
                audit.state, audit.progress = 'completed', 100
                audit.findings, audit.score = cached.findings, cached.score
                audit.finished_at, audit.cached = now, True
                audit.save()
            record('requested.' + audit.tool)
            if cached:
                record('cached.' + audit.tool)
                record('completed.' + audit.tool)
    except QueueFull:
        return Response({'detail': 'La cola está llena. Inténtalo más tarde.'}, status=503)
    return Response(AuditSerializer(audit, context={'language': request.GET.get('lang', 'es')}).data, status=201 if cached else 202)


def available_audit(id):
    return get_object_or_404(Audit, pk=id, created_at__gte=timezone.now() - timedelta(days=7))


@api_view(['GET'])
def detail(request, id):
    return Response(AuditSerializer(available_audit(id), context={'language': request.GET.get('lang', 'es')}).data)
