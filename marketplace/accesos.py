"""
Sesión de las cuentas públicas (clientes y profesionales).

Cada Registro tiene un usuario nativo de Django (auth.User, enlazado en
Registro.usuario). Al ingresar se usa login() y al salir logout() de
django.contrib.auth, y además se guarda el id del Registro en la sesión.
La contraseña se compara contra su hash (Registro.check_password) y nunca se
guarda en texto plano. El usuario nativo de una cuenta pública NUNCA es
is_staff: el personal administrativo entra por /gestion/ o /admin/.
"""
from functools import wraps
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.shortcuts import redirect
from django.urls import reverse

from .models import Registro

SESION_CLAVE = 'registro_id'


def registro_actual(request):
    """Devuelve el Registro con sesión iniciada o None (una sola consulta por petición)."""
    if not hasattr(request, '_registro_cache'):
        registro_id = request.session.get(SESION_CLAVE)
        request._registro_cache = None
        if registro_id:
            request._registro_cache = (
                Registro.objects.select_related('profesional').filter(pk=registro_id).first()
            )
    return request._registro_cache


def _usuario_de(registro):
    """
    Devuelve el usuario nativo de Django (auth.User) de una cuenta pública y lo
    crea la primera vez. Nunca es personal administrativo (is_staff=False).
    """
    User = get_user_model()
    usuario = registro.usuario
    if usuario is None:
        nombre = f'cuenta_{registro.pk}'
        usuario = User.objects.filter(username=nombre).first() or User(username=nombre)
    usuario.email = registro.email
    usuario.first_name = registro.nombre[:150]
    usuario.last_name = registro.apellido[:150]
    usuario.is_staff = False
    usuario.is_superuser = False
    if registro.password:
        usuario.password = registro.password      # el mismo hash que ya validamos
    else:
        usuario.set_unusable_password()
    usuario.save()
    if registro.usuario_id != usuario.pk:
        registro.usuario = usuario
        registro.save(update_fields=['usuario'])
    return usuario


def iniciar_sesion(request, registro):
    # login() de Django: guarda al usuario en la sesión, cambia la clave de sesión
    # (evita fijación de sesión) y actualiza last_login.
    usuario = _usuario_de(registro)
    login(request, usuario, backend='django.contrib.auth.backends.ModelBackend')
    request.session[SESION_CLAVE] = registro.pk
    request._registro_cache = registro


def cerrar_sesion(request):
    # logout() de Django: borra toda la sesión (usuario nativo + id del Registro).
    logout(request)
    request._registro_cache = None


def registro_requerido(tipo=None):
    """
    Decorador para vistas que exigen una cuenta con sesión iniciada.
    Si se indica tipo ('cliente' o 'profesional'), también exige ese tipo.
    Deja la cuenta disponible como request.registro.
    """
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            registro = registro_actual(request)
            if registro is None:
                messages.info(request, 'Inicia sesión para continuar.')
                return redirect(f"{reverse('ingresar')}?next={quote(request.get_full_path())}")
            if tipo and registro.tipo_usuario != tipo:
                solo = 'clientes' if tipo == 'cliente' else 'profesionales'
                messages.error(request, f'Esta sección es solo para cuentas de {solo}.')
                return redirect('lista_servicios')
            request.registro = registro
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador
