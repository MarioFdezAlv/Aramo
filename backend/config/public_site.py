"""Public, owner-supplied content. Never put credentials in this document."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.core.validators import validate_email
from django.core.exceptions import ValidationError


def load_site(path, required=False):
    if not path:
        if required:
            raise ImproperlyConfigured('PUBLIC_SITE_FILE es obligatorio en producción.')
        return None
    try:
        data = json.loads(Path(path).read_text())
        # Explicit allowlist: an accidental extra secret must never become a public field.
        if set(data) != {'origin', 'owner', 'email', 'repository', 'offers', 'pages'}:
            raise ValueError('Campos de configuración no válidos')
        for key in ('origin', 'repository'):
            url = urlsplit(data[key])
            if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment:
                raise ValueError('Se requieren enlaces HTTPS públicos')
        origin = urlsplit(data['origin'])
        if origin.path not in ('', '/') or origin.port not in (None, 443):
            raise ValueError('El origen no puede tener ruta ni puerto alternativo')
        data['origin'] = data['origin'].rstrip('/')
        validate_email(data['email'])
        def content(value):
            if not isinstance(value, str) or not value.strip() or len(value) > 12000:
                raise ValueError('Falta contenido público')
        content(data['owner'])
        if set(data['pages']) != {'sobre-nosotros', 'privacidad', 'aviso-legal', 'codigo-abierto'}:
            raise ValueError('Faltan páginas públicas')
        for paragraphs in data['pages'].values():
            if not isinstance(paragraphs, list) or not paragraphs:
                raise ValueError('Cada página necesita párrafos revisados')
            for paragraph in paragraphs:
                content(paragraph)
        if not isinstance(data['offers'], list) or not 0 <= len(data['offers']) <= 20:
            raise ValueError('Se admite una lista vacía de servicios en fase de interés')
        for offer in data['offers']:
            if set(offer) != {'title', 'price', 'scope'}:
                raise ValueError('Cada tarifa necesita title, price y scope')
            for value in offer.values():
                content(value)
        return data
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ValidationError) as exc:
        raise ImproperlyConfigured('PUBLIC_SITE_FILE no válido: revisa la plantilla y sus campos.') from exc


def production_security(env, site):
    """Fail closed before starting an accidentally insecure production process."""
    if env.get('ARAMO_ENV', 'local') not in ('local', 'production'):
        raise ImproperlyConfigured('ARAMO_ENV debe ser local o production.')
    if env.get('ARAMO_ENV') != 'production':
        return {}
    key = env.get('DJANGO_SECRET_KEY', '')
    if len(key) < 50 or len(set(key)) < 5 or any(s in key.lower() for s in ('test', 'example', 'build-only', 'change-me')):
        raise ImproperlyConfigured('Se requiere una clave de producción aleatoria.')
    if env.get('TEST_POSTGRES') or env.get('DJANGO_SETTINGS_MODULE', 'config.settings') != 'config.settings':
        raise ImproperlyConfigured('La configuración de pruebas no es válida en producción.')
    if not site or env.get('TRUST_PROXY') != '1' or env.get('HTTPS') != '1':
        raise ImproperlyConfigured('Producción requiere contenido público y proxy HTTPS de confianza.')
    host = urlsplit(site['origin']).hostname
    if env.get('ALLOWED_HOSTS') != host:
        raise ImproperlyConfigured('ALLOWED_HOSTS debe coincidir exactamente con el dominio público.')
    return {
        'ALLOWED_HOSTS': [host, '127.0.0.1'],  # Internal container health check only.
        'SECURE_PROXY_SSL_HEADER': ('HTTP_X_FORWARDED_PROTO', 'https'),
        'SECURE_SSL_REDIRECT': True,
        'SECURE_REDIRECT_EXEMPT': [r'^api/health/$'],
        'SECURE_HSTS_SECONDS': 31536000,
        'SESSION_COOKIE_SECURE': True,
        'CSRF_COOKIE_SECURE': True,
        'CSRF_TRUSTED_ORIGINS': [site['origin']],
    }
