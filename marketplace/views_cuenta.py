"""
Vistas públicas de las cuentas (no requieren ser administrador).

Cliente:     solicitar un servicio (Crear), ver sus solicitudes (Leer),
             editar el mensaje (Actualizar) y cancelar (Eliminar).
Profesional: crear/editar su perfil, administrar los servicios que ofrece
             (CRUD de sus fichas) y responder las solicitudes que recibe.

Cada vista comprueba que el registro pertenezca a quien tiene la sesión:
un usuario nunca puede ver ni modificar datos de otro.
"""
from functools import partial

from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .cookies import requiere_cookies_necesarias
from .accesos import registro_actual, registro_requerido, iniciar_sesion, cerrar_sesion
from .forms import IngresarForm, PerfilProfesionalForm, FichaPropiaForm, SolicitudClienteForm
from .models import Registro, FichaServicio, Solicitud
from .utilidades import listar
from .views_crud import _formulario, _eliminar

# Cambios de estado que puede hacer el profesional: estado actual -> estados permitidos.
TRANSICIONES = {
    'pendiente': ('aceptada', 'rechazada'),
    'aceptada': ('finalizada',),
}


# ---------------------------------------------------------------------------
# Sesión
# ---------------------------------------------------------------------------

@requiere_cookies_necesarias
def ingresar(request):
    """Inicia sesión con correo y contraseña."""
    if registro_actual(request):
        return redirect('lista_servicios')

    siguiente = request.POST.get('next') or request.GET.get('next', '')

    if request.method == 'POST':
        form = IngresarForm(request.POST, request=request)
        if form.is_valid():
            registro = Registro.objects.filter(email__iexact=form.cleaned_data['email']).first()
            # Mismo mensaje si falla el correo o la contraseña: no revela qué correos existen.
            if registro and registro.check_password(form.cleaned_data['clave']):
                iniciar_sesion(request, registro)
                messages.success(request, f'Hola, {registro.nombre}. Iniciaste sesión.')
                # Solo redirigimos a rutas de este mismo sitio (evita redirecciones abiertas).
                if siguiente and url_has_allowed_host_and_scheme(
                    siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(siguiente)
                if registro.tipo_usuario == 'profesional':
                    return redirect('mis_servicios')
                return redirect('lista_servicios')
            form.add_error(None, 'Correo o contraseña incorrectos.')
    else:
        form = IngresarForm(request=request)

    return render(request, 'marketplace/cuenta/ingresar.html', {'form': form, 'siguiente': siguiente})


@require_POST
def salir(request):
    """Cierra la sesión (solo por POST, con token CSRF)."""
    cerrar_sesion(request)
    messages.success(request, 'Cerraste sesión.')
    return redirect('lista_servicios')


# ---------------------------------------------------------------------------
# Cliente: solicitudes
# ---------------------------------------------------------------------------

@registro_requerido('cliente')
def solicitar_ficha(request, ficha_id):
    """CREATE: el cliente elige una ficha (profesional + servicio) y la solicita."""
    ficha = get_object_or_404(
        FichaServicio.objects.select_related('servicio__categoria', 'profesional'),
        pk=ficha_id, disponible=True,
    )

    ya_pendiente = Solicitud.objects.filter(
        cliente=request.registro, ficha=ficha, estado='pendiente'
    ).exists()
    if ya_pendiente:
        messages.info(request, 'Ya tienes una solicitud pendiente para este servicio con este profesional.')
        return redirect('mis_solicitudes')

    if request.method == 'POST':
        form = SolicitudClienteForm(request.POST)
        if form.is_valid():
            solicitud = form.save(commit=False)
            solicitud.cliente = request.registro   # lo fija el servidor, no el formulario
            solicitud.ficha = ficha
            solicitud.save()
            messages.success(request, 'Solicitud enviada. El profesional la verá en su panel.')
            return redirect('mis_solicitudes')
    else:
        form = SolicitudClienteForm()

    contexto = {
        'form': form, 'ficha': ficha, 'edicion': False,
        'titulo': 'Solicitar profesional', 'boton': 'Enviar solicitud',
    }
    return render(request, 'marketplace/cuenta/solicitar.html', contexto)


@registro_requerido()
def mis_solicitudes(request):
    """
    READ: el cliente ve las solicitudes que hizo; el profesional, las que recibió.
    """
    registro = request.registro
    solicitudes = Solicitud.objects.select_related('cliente', 'ficha__servicio', 'ficha__profesional')

    # --- Condicional (if): cada tipo de cuenta ve datos distintos ---
    if registro.tipo_usuario == 'profesional':
        if registro.profesional is None:
            messages.info(request, 'Primero completa tu perfil profesional.')
            return redirect('mi_perfil')
        solicitudes = solicitudes.filter(ficha__profesional=registro.profesional)
    else:
        solicitudes = solicitudes.filter(cliente=registro)

    contexto = listar(request, solicitudes.order_by('-creado_en'))
    contexto['es_profesional'] = registro.tipo_usuario == 'profesional'
    return render(request, 'marketplace/cuenta/solicitudes.html', contexto)


@registro_requerido('cliente')
def solicitud_mia_editar(request, pk):
    """UPDATE: el cliente corrige el mensaje mientras la solicitud sigue pendiente."""
    solicitud = get_object_or_404(
        Solicitud.objects.select_related('ficha__servicio__categoria', 'ficha__profesional'),
        pk=pk, cliente=request.registro,
    )
    if solicitud.estado != 'pendiente':
        messages.error(request, 'Solo puedes editar solicitudes pendientes.')
        return redirect('mis_solicitudes')

    if request.method == 'POST':
        form = SolicitudClienteForm(request.POST, instance=solicitud)
        if form.is_valid():
            form.save()
            messages.success(request, 'Solicitud actualizada.')
            return redirect('mis_solicitudes')
    else:
        form = SolicitudClienteForm(instance=solicitud)

    contexto = {
        'form': form, 'ficha': solicitud.ficha, 'edicion': True,
        'titulo': 'Editar solicitud', 'boton': 'Guardar cambios',
    }
    return render(request, 'marketplace/cuenta/solicitar.html', contexto)


@registro_requerido('cliente')
def solicitud_mia_cancelar(request, pk):
    """DELETE: el cliente cancela una solicitud pendiente (pide confirmación)."""
    solicitud = get_object_or_404(
        Solicitud.objects.select_related('ficha__servicio', 'ficha__profesional'),
        pk=pk, cliente=request.registro,
    )
    if solicitud.estado != 'pendiente':
        messages.error(request, 'Solo puedes cancelar solicitudes pendientes.')
        return redirect('mis_solicitudes')

    return _eliminar(
        request, solicitud, 'mis_solicitudes',
        inicio_url='mis_solicitudes', inicio_etiqueta='Mis solicitudes',
        pregunta='¿Cancelar esta solicitud?', boton='Sí, cancelar',
        detalle=(
            f'Vas a cancelar tu solicitud de {solicitud.ficha.servicio.nombre} '
            f'a {solicitud.ficha.profesional.nombre}. Esta acción no se puede deshacer.'
        ),
        mensaje_ok='Solicitud cancelada.',
    )


# ---------------------------------------------------------------------------
# Profesional: perfil, servicios y respuesta a solicitudes
# ---------------------------------------------------------------------------

def _perfil_o_none(request):
    """Perfil público del profesional con sesión; si aún no lo creó, avisa y devuelve None."""
    perfil = request.registro.profesional
    if perfil is None:
        messages.info(request, 'Primero completa tu perfil profesional.')
    return perfil


@registro_requerido('profesional')
def mi_perfil(request):
    """CREATE / UPDATE del perfil público del profesional (tabla Profesional)."""
    registro = request.registro
    perfil = registro.profesional

    if request.method == 'POST':
        form = PerfilProfesionalForm(request.POST, instance=perfil)
        if form.is_valid():
            era_nuevo = perfil is None
            perfil = form.save()
            if era_nuevo:
                # Enlaza la cuenta con el perfil recién creado.
                registro.profesional = perfil
                registro.save(update_fields=['profesional'])
                messages.success(request, 'Perfil creado. Ahora agrega los servicios que ofreces.')
                return redirect('mis_servicios')
            messages.success(request, 'Perfil actualizado.')
            return redirect('mi_perfil')
    else:
        inicial = {}
        if perfil is None:
            inicial = {
                'nombre': f'{registro.nombre} {registro.apellido}'.strip(),
                'ciudad': registro.ciudad,
            }
        form = PerfilProfesionalForm(instance=perfil, initial=inicial)

    return render(request, 'marketplace/cuenta/perfil.html', {'form': form, 'perfil': perfil})


@registro_requerido('profesional')
def mis_servicios(request):
    """READ: los servicios que ofrece el profesional (sus fichas)."""
    perfil = _perfil_o_none(request)
    if perfil is None:
        return redirect('mi_perfil')

    fichas = perfil.fichas.select_related('servicio__categoria').order_by('servicio__nombre')
    contexto = listar(request, fichas)
    contexto['perfil'] = perfil
    return render(request, 'marketplace/cuenta/servicios.html', contexto)


@registro_requerido('profesional')
def mi_servicio_crear(request):
    """CREATE: el profesional agrega un servicio a su perfil."""
    perfil = _perfil_o_none(request)
    if perfil is None:
        return redirect('mi_perfil')
    return _formulario(
        request, partial(FichaPropiaForm, profesional=perfil),
        'Agregar un servicio', 'mis_servicios',
        inicio_url='mis_servicios', inicio_etiqueta='Mis servicios',
    )


@registro_requerido('profesional')
def mi_servicio_editar(request, pk):
    """UPDATE: solo se pueden editar fichas del propio perfil."""
    perfil = _perfil_o_none(request)
    if perfil is None:
        return redirect('mi_perfil')
    ficha = get_object_or_404(FichaServicio, pk=pk, profesional=perfil)
    return _formulario(
        request, partial(FichaPropiaForm, profesional=perfil),
        'Editar servicio', 'mis_servicios', ficha,
        inicio_url='mis_servicios', inicio_etiqueta='Mis servicios',
    )


@registro_requerido('profesional')
def mi_servicio_eliminar(request, pk):
    """DELETE: quita un servicio del perfil (si no tiene solicitudes asociadas)."""
    perfil = _perfil_o_none(request)
    if perfil is None:
        return redirect('mi_perfil')
    ficha = get_object_or_404(FichaServicio, pk=pk, profesional=perfil)
    return _eliminar(
        request, ficha, 'mis_servicios',
        inicio_url='mis_servicios', inicio_etiqueta='Mis servicios',
        mensaje_protegido=(
            'No se puede eliminar este servicio porque ya tiene solicitudes. '
            'Edítalo y desmarca "Disponible" para que deje de aparecer.'
        ),
    )


@registro_requerido('profesional')
@require_POST
def solicitud_estado(request, pk):
    """UPDATE: el profesional acepta, rechaza o finaliza una solicitud recibida."""
    perfil = _perfil_o_none(request)
    if perfil is None:
        return redirect('mi_perfil')

    solicitud = get_object_or_404(Solicitud, pk=pk, ficha__profesional=perfil)
    nuevo_estado = request.POST.get('estado')

    if nuevo_estado in TRANSICIONES.get(solicitud.estado, ()):
        solicitud.estado = nuevo_estado
        solicitud.save(update_fields=['estado'])
        messages.success(request, f'Solicitud {solicitud.get_estado_display().lower()}.')
    else:
        messages.error(request, 'Ese cambio de estado no es válido.')
    return redirect('mis_solicitudes')
