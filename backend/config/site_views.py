from django.conf import settings
from monitoring.service import record
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def site(request):
    record('page.load')
    site = dict(settings.PUBLIC_SITE) if settings.PUBLIC_SITE else None
    if site:
        site['offers'] = []
    response = JsonResponse({'site': site})
    response['Cache-Control'] = 'no-store'
    return response
