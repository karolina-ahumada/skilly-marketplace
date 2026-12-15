"""
CRUD (Crear, Leer, Actualizar, Eliminar) de todas las tablas, en /gestion/.

Cada tabla tiene 4 vistas: lista (Leer), crear, editar y eliminar.
Crear/editar comparten el helper _formulario() y eliminar usa _eliminar(),
así cada vista solo indica QUÉ modelo y formulario usar.

Solo entra personal administrativo (is_staff): si no hay sesión iniciada,
@solo_personal redirige al login del panel (/gestion/ingresar/).
Además, cada vista exige el permiso nativo de Django de su tabla y acción
(@con_permiso: view_, add_, change_ o delete_<modelo>). El superusuario los
tiene todos; el grupo "Moderadores" solo algunos. Sin el permiso: error 403.

Los helpers _formulario() y _eliminar() también los reutilizan las vistas
públicas de views_cuenta.py (indicando a dónde vuelve el "breadcrumb").
"""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.db.models import Count, ProtectedError
from django.shortcuts import render, redirect, get_object_or_404

from .forms import (
    CategoriaForm, ServicioForm, ProfesionalForm,
    FichaServicioForm, RegistroForm, SolicitudForm,
)
from .models import Categoria, Servicio, Profesional, FichaServicio, Registro, Solicitud
from .utilidades import listar


def solo_personal(vista):
    """
    Deja pasar solo al personal administrativo (is_staff). Sin sesión, redirige a
    /gestion/ingresar/, que usa el diseño de Skilly en vez de la pantalla de /admin/.
    """
    return staff_member_required(vista, login_url='gestion_ingresar')


def con_permiso(permiso):
    """
    Personal administrativo que además tiene el permiso de Django indicado,
    por ejemplo 'marketplace.delete_categoria'. Si le falta, responde 403.
    """
    def decorador(vista):
        return solo_personal(permission_required(permiso, raise_exception=True)(vista))
    return decorador


# ---------------------------------------------------------------------------
# Helpers compartidos
# ---------------------------------------------------------------------------

def _formulario(request, form_class, titulo, url_lista, instancia=None,
                inicio_url='gestion', inicio_etiqueta='Gestión', confirmar=None):
    """
    Crear (instancia=None) o editar (instancia existente) con el mismo formulario.
    GET muestra el formulario; POST valida y guarda en MySQL.
    Al editar siempre se pide confirmación antes de guardar (confirmar = la pregunta).
    """
    if confirmar is None and instancia is not None:
        confirmar = '¿Guardar los cambios?'
    if request.method == 'POST':
        form = form_class(request.POST, instance=instancia)
        # --- Condicional (if): solo guardamos si los datos son válidos ---
        if form.is_valid():
            objeto = form.save()
            messages.success(request, f'"{objeto}" se guardó correctamente.')
            return redirect(url_lista)
    else:
        form = form_class(instance=instancia)

    contexto = {
        'form': form, 'titulo': titulo, 'url_lista': url_lista,
        'inicio_url': inicio_url, 'inicio_etiqueta': inicio_etiqueta,
        'confirmar': confirmar,
    }
    return render(request, 'marketplace/crud/formulario.html', contexto)


def _eliminar(request, objeto, url_lista, aviso='', inicio_url='gestion',
              inicio_etiqueta='Gestión', pregunta='¿Eliminar este registro?',
              boton='Sí, eliminar', detalle='', mensaje_ok='', mensaje_protegido=''):
    """GET pide confirmación; POST elimina el registro de la base de datos."""
    if request.method == 'POST':
        nombre = str(objeto)
        try:
            objeto.delete()
            messages.success(request, mensaje_ok or f'"{nombre}" se eliminó correctamente.')
        except ProtectedError:
            # Solicitud.ficha usa on_delete=PROTECT: no se borran fichas con solicitudes.
            messages.error(
                request,
                mensaje_protegido
                or f'No se puede eliminar "{nombre}" porque hay solicitudes que dependen de él. '
                   'Elimina primero esas solicitudes.'
            )
        return redirect(url_lista)

    contexto = {
        'objeto': objeto, 'aviso': aviso, 'url_lista': url_lista,
        'inicio_url': inicio_url, 'inicio_etiqueta': inicio_etiqueta,
        'pregunta': pregunta, 'boton': boton, 'detalle': detalle,
    }
    return render(request, 'marketplace/crud/confirmar_eliminar.html', contexto)


@solo_personal
def gestion(request):
    """Panel con el total de registros de cada tabla que el usuario puede ver."""
    tablas = [
        ('Categorías', '🗂️', 'categoria_lista', Categoria),
        ('Servicios', '🛠️', 'servicio_lista', Servicio),
        ('Profesionales', '👤', 'profesional_lista', Profesional),
        ('Fichas de servicio', '📋', 'ficha_lista', FichaServicio),
        ('Registros', '📝', 'registro_lista', Registro),
        ('Solicitudes', '📨', 'solicitud_lista', Solicitud),
    ]
    visibles = [
        {'nombre': nombre, 'icono': icono, 'url': url, 'total': modelo.objects.count()}
        for nombre, icono, url, modelo in tablas
        # Solo las tablas para las que tiene el permiso "view" (el superusuario, todas).
        if request.user.has_perm(f'marketplace.view_{modelo._meta.model_name}')
    ]
    return render(request, 'marketplace/crud/gestion.html', {'tablas': visibles})


# ---------------------------------------------------------------------------
# Categoria
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_categoria')
def categoria_lista(request):
    categorias = Categoria.objects.annotate(total_servicios=Count('servicios')).order_by('nombre')
    contexto = listar(request, categorias, ('nombre', 'slug'))
    return render(request, 'marketplace/crud/categoria_lista.html', contexto)


@con_permiso('marketplace.add_categoria')
def categoria_crear(request):
    return _formulario(request, CategoriaForm, 'Nueva categoría', 'categoria_lista')


@con_permiso('marketplace.change_categoria')
def categoria_editar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    return _formulario(request, CategoriaForm, 'Editar categoría', 'categoria_lista', categoria)


@con_permiso('marketplace.delete_categoria')
def categoria_eliminar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    aviso = 'También se eliminarán sus servicios y las fichas de esos servicios.'
    return _eliminar(request, categoria, 'categoria_lista', aviso)


# ---------------------------------------------------------------------------
# Servicio
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_servicio')
def servicio_lista(request):
    servicios = (
        Servicio.objects.select_related('categoria')
        .annotate(total_fichas=Count('fichas'))
        .order_by('categoria__nombre', 'nombre')
    )
    contexto = listar(request, servicios, ('nombre', 'categoria__nombre'))
    return render(request, 'marketplace/crud/servicio_lista.html', contexto)


@con_permiso('marketplace.add_servicio')
def servicio_crear(request):
    return _formulario(request, ServicioForm, 'Nuevo servicio', 'servicio_lista')


@con_permiso('marketplace.change_servicio')
def servicio_editar(request, pk):
    servicio = get_object_or_404(Servicio, pk=pk)
    return _formulario(request, ServicioForm, 'Editar servicio', 'servicio_lista', servicio)


@con_permiso('marketplace.delete_servicio')
def servicio_eliminar(request, pk):
    servicio = get_object_or_404(Servicio, pk=pk)
    aviso = 'También se eliminarán las fichas de este servicio.'
    return _eliminar(request, servicio, 'servicio_lista', aviso)


# ---------------------------------------------------------------------------
# Profesional
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_profesional')
def profesional_lista(request):
    profesionales = Profesional.objects.annotate(total_fichas=Count('fichas')).order_by('-calificacion', 'nombre')
    contexto = listar(request, profesionales, ('nombre', 'especialidad', 'ciudad'))
    return render(request, 'marketplace/crud/profesional_lista.html', contexto)


@con_permiso('marketplace.add_profesional')
def profesional_crear(request):
    return _formulario(request, ProfesionalForm, 'Nuevo profesional', 'profesional_lista')


@con_permiso('marketplace.change_profesional')
def profesional_editar(request, pk):
    profesional = get_object_or_404(Profesional, pk=pk)
    return _formulario(request, ProfesionalForm, 'Editar profesional', 'profesional_lista', profesional)


@con_permiso('marketplace.delete_profesional')
def profesional_eliminar(request, pk):
    profesional = get_object_or_404(Profesional, pk=pk)
    aviso = 'También se eliminarán sus fichas de servicio.'
    return _eliminar(request, profesional, 'profesional_lista', aviso)


# ---------------------------------------------------------------------------
# FichaServicio
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_fichaservicio')
def ficha_lista(request):
    fichas = FichaServicio.objects.select_related('servicio', 'profesional').order_by(
        'servicio__nombre', 'profesional__nombre'
    )
    contexto = listar(request, fichas, ('servicio__nombre', 'profesional__nombre'))
    return render(request, 'marketplace/crud/ficha_lista.html', contexto)


@con_permiso('marketplace.add_fichaservicio')
def ficha_crear(request):
    return _formulario(request, FichaServicioForm, 'Nueva ficha de servicio', 'ficha_lista')


@con_permiso('marketplace.change_fichaservicio')
def ficha_editar(request, pk):
    ficha = get_object_or_404(FichaServicio, pk=pk)
    return _formulario(request, FichaServicioForm, 'Editar ficha de servicio', 'ficha_lista', ficha)


@con_permiso('marketplace.delete_fichaservicio')
def ficha_eliminar(request, pk):
    ficha = get_object_or_404(FichaServicio, pk=pk)
    return _eliminar(request, ficha, 'ficha_lista')


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_registro')
def registro_lista(request):
    registros = Registro.objects.order_by('-creado_en')
    contexto = listar(request, registros, ('nombre', 'apellido', 'email', 'ciudad'))
    return render(request, 'marketplace/crud/registro_lista.html', contexto)


@con_permiso('marketplace.add_registro')
def registro_crear(request):
    return _formulario(request, RegistroForm, 'Nuevo registro', 'registro_lista',
                       confirmar='¿Confirmas que quieres crear este usuario?')


@con_permiso('marketplace.change_registro')
def registro_editar(request, pk):
    registro = get_object_or_404(Registro, pk=pk)
    return _formulario(request, RegistroForm, 'Editar registro', 'registro_lista', registro)


@con_permiso('marketplace.delete_registro')
def registro_eliminar(request, pk):
    registro = get_object_or_404(Registro, pk=pk)
    aviso = 'También se eliminarán las solicitudes de este registro.'
    return _eliminar(request, registro, 'registro_lista', aviso)


# ---------------------------------------------------------------------------
# Solicitud
# ---------------------------------------------------------------------------

@con_permiso('marketplace.view_solicitud')
def solicitud_lista(request):
    solicitudes = Solicitud.objects.select_related(
        'cliente', 'ficha__servicio', 'ficha__profesional'
    ).order_by('-creado_en')
    contexto = listar(
        request, solicitudes,
        ('cliente__nombre', 'ficha__servicio__nombre', 'ficha__profesional__nombre'),
    )
    return render(request, 'marketplace/crud/solicitud_lista.html', contexto)


@con_permiso('marketplace.add_solicitud')
def solicitud_crear(request):
    return _formulario(request, SolicitudForm, 'Nueva solicitud', 'solicitud_lista')


@con_permiso('marketplace.change_solicitud')
def solicitud_editar(request, pk):
    solicitud = get_object_or_404(Solicitud, pk=pk)
    return _formulario(request, SolicitudForm, 'Editar solicitud', 'solicitud_lista', solicitud)


@con_permiso('marketplace.delete_solicitud')
def solicitud_eliminar(request, pk):
    solicitud = get_object_or_404(Solicitud, pk=pk)
    return _eliminar(request, solicitud, 'solicitud_lista')
