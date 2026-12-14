"""Versioned draft tariffs shared by web and PDF; no external translation service."""
import json
from functools import lru_cache
from pathlib import Path

from django.http import JsonResponse
from django.views.decorators.http import require_GET

LANGUAGES = ('es', 'ca', 'gl', 'eu', 'ast', 'oc', 'en', 'fr', 'pt')


@lru_cache(maxsize=9)
def catalogue(language):
    language = language if language in LANGUAGES else 'es'
    return json.loads((Path(__file__).parent / 'locales' / f'{language}.json').read_text())


@require_GET
def offers(request):
    return JsonResponse(catalogue(request.GET.get('lang', 'es')))
