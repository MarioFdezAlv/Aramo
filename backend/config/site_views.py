from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def site(request):
    return JsonResponse({'site': settings.PUBLIC_SITE})
