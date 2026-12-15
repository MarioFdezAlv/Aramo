"""Compatibility endpoint: store interest locally, never send email."""
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(['POST'])
def contact(request):
    return Response({'detail': 'Utiliza el formulario de interés.'}, status=410)
