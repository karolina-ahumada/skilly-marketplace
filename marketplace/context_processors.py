from . import cookies
from .accesos import registro_actual


def cuenta(request):
    """Deja la cuenta con sesión iniciada disponible en todos los templates (navbar)."""
    return {'registro_actual': registro_actual(request)}


def aviso_cookies(request):
    """Datos del aviso de cookies para base.html: si ya decidió y qué aceptó."""
    return {
        'cookies_decidido': cookies.eleccion(request) is not None,
        'cookies_necesarias': cookies.permite_necesarias(request),
        'cookies_preferencias': cookies.permite_preferencias(request),
    }
