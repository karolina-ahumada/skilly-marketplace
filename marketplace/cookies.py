"""
Cookies de Skilly y consentimiento del usuario.

Hay dos tipos de cookies y el usuario elige cuáles permite:
- Necesarias: sesión, protección CSRF y mensajes. Si las rechaza, el sitio se
  puede recorrer, pero no se crea sesión: no puede registrarse ni iniciar sesión.
- Preferencias: recuerdan el nivel elegido al filtrar profesionales.

La elección se guarda en la cookie "consentimiento_cookies", por ejemplo
"necesarias-si_preferencias-no".
"""
from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

COOKIE_CONSENTIMIENTO = 'consentimiento_cookies'
COOKIE_NIVEL = 'nivel_preferido'

DURACION_CONSENTIMIENTO = 60 * 60 * 24 * 180  # 6 meses
DURACION_NIVEL = 60 * 60 * 24 * 30             # 30 días

# Lo que se le explica al usuario en el aviso y en la página /cookies/.
COOKIES_DEL_SITIO = [
    {'nombre': 'sessionid', 'tipo': 'Necesaria', 'duracion': 'Hasta cerrar sesión (máx. 2 semanas)',
     'para_que': 'Mantener tu sesión iniciada y guardar la pregunta de verificación del inicio de sesión.'},
    {'nombre': 'csrftoken', 'tipo': 'Necesaria', 'duracion': '1 año',
     'para_que': 'Proteger los formularios contra envíos falsos desde otros sitios (CSRF). '
                 'Se crea al mostrar cualquier formulario, incluido el de esta elección.'},
    {'nombre': 'messages', 'tipo': 'Necesaria', 'duracion': 'Hasta mostrar el aviso',
     'para_que': 'Mostrar los mensajes de confirmación, como "Se guardó correctamente".'},
    {'nombre': COOKIE_CONSENTIMIENTO, 'tipo': 'Registro de tu elección', 'duracion': '6 meses',
     'para_que': 'Recordar qué cookies aceptaste o rechazaste, para no volver a preguntarte.'},
    {'nombre': COOKIE_NIVEL, 'tipo': 'Preferencias', 'duracion': '30 días',
     'para_que': 'Recordar el nivel que elegiste al filtrar profesionales (por ejemplo "Avanzado").'},
]


def valor_consentimiento(necesarias, preferencias):
    """Arma el valor de la cookie, por ejemplo 'necesarias-si_preferencias-no'."""
    def si_no(acepta):
        return 'si' if acepta else 'no'
    return f'necesarias-{si_no(necesarias)}_preferencias-{si_no(preferencias)}'


# Los 4 valores válidos de la cookie y lo que significa cada uno.
_ELECCIONES = {
    valor_consentimiento(n, p): {'necesarias': n, 'preferencias': p}
    for n in (True, False) for p in (True, False)
}


def eleccion(request):
    """Devuelve {'necesarias': bool, 'preferencias': bool} o None si aún no elige."""
    # La cookie la puede editar el usuario: solo aceptamos los 4 valores conocidos.
    return _ELECCIONES.get(request.COOKIES.get(COOKIE_CONSENTIMIENTO))


def permite_necesarias(request):
    # Mientras no elija, el sitio funciona normal (el aviso le pide decidir).
    actual = eleccion(request)
    return actual is None or actual['necesarias']


def permite_preferencias(request):
    actual = eleccion(request)
    return actual is not None and actual['preferencias']


def faltan_cookies_necesarias(request):
    """Explica por qué no puede seguir y lo lleva a la página de cookies."""
    messages.error(
        request,
        'Para registrarte o iniciar sesión debes aceptar las cookies necesarias: '
        'con ellas mantenemos tu sesión iniciada.'
    )
    return redirect('preferencias_cookies')


def requiere_cookies_necesarias(vista):
    """
    Decorador para las vistas que crean una sesión (los dos inicios de sesión).
    Si el usuario rechazó las cookies necesarias, no lo deja seguir.
    """
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not permite_necesarias(request):
            return faltan_cookies_necesarias(request)
        return vista(request, *args, **kwargs)
    return envoltura
