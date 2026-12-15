from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme

from .accesos import registro_actual, iniciar_sesion
from .forms import RegistroPublicoForm
from .models import Categoria, Servicio, Profesional, FichaServicio
from . import cookies
from .cookies import COOKIE_NIVEL


def inicio(request):
    """
    Vista 1: registro dual (Profesional / Cliente).
    El parámetro ?tipo= en la URL decide qué formulario mostrar,
    igual que el toggle "Soy Profesional / Soy Cliente" del diseño.
    Al registrarse, la persona queda con la sesión iniciada.
    """
    # Quien ya tiene sesión no necesita registrarse otra vez.
    if registro_actual(request):
        return redirect('lista_servicios')

    # --- Variable + condicional (if): qué tipo de formulario corresponde ---
    if request.method == 'POST':
        tipo_seleccionado = request.POST.get('tipo_usuario', 'profesional')
    else:
        tipo_seleccionado = request.GET.get('tipo', 'profesional')
    if tipo_seleccionado not in ('profesional', 'cliente'):
        tipo_seleccionado = 'profesional'

    if request.method == 'POST' and not cookies.permite_necesarias(request):
        # Registrarse abre una sesión: sin cookies necesarias no se puede.
        return cookies.faltan_cookies_necesarias(request)

    if request.method == 'POST':
        # El ModelForm valida campos obligatorios, correo único y contraseña segura;
        # si algo falla, vuelve a mostrar el formulario con lo que la persona escribió.
        form = RegistroPublicoForm(request.POST, tipo=tipo_seleccionado)
        if form.is_valid():
            registro = form.save()
            iniciar_sesion(request, registro)
            if registro.tipo_usuario == 'profesional':
                messages.success(
                    request, '¡Registro exitoso! Completa tu perfil para aparecer en Skilly.'
                )
                return redirect('mi_perfil')
            messages.success(request, '¡Registro exitoso! Ya puedes explorar los servicios.')
            return redirect('lista_servicios')
        messages.error(request, 'Revisa los campos marcados e inténtalo de nuevo.')
    else:
        form = RegistroPublicoForm(tipo=tipo_seleccionado)

    contexto = {'tipo_seleccionado': tipo_seleccionado, 'form': form}
    return render(request, 'marketplace/inicio.html', contexto)


def lista_servicios(request):
    """
    Vista 2: grid de categorías de servicio, con el conteo de
    profesionales disponibles en cada una (usa un ciclo for).
    """
    categorias = []

    # --- Ciclo FOR: recorremos las categorías y calculamos su conteo ---
    for cat in Categoria.objects.all():
        total = Profesional.objects.filter(fichas__servicio__categoria=cat).distinct().count()
        categorias.append({
            'slug': cat.slug,
            'nombre': cat.nombre,
            'icono': cat.icono,
            'total': total,
        })

    contexto = {'categorias': categorias}
    return render(request, 'marketplace/lista_servicios.html', contexto)


def profesionales_por_categoria(request, categoria_slug):
    """
    Vista 3: profesionales de una categoría, filtrables por nivel
    (Todos / Emergente / Capacitado / Avanzado / Innovador).
    También lista los servicios de la categoría.
    """
    # --- Cookie: recordamos el último nivel elegido como preferencia del usuario ---
    # Solo si el usuario aceptó las cookies de preferencias (aviso de cookies).
    # Si la URL trae ?nivel= se usa ese; si no, el guardado en la cookie.
    # La cookie la puede editar el usuario, así que solo aceptamos valores válidos.
    usar_cookie = cookies.permite_preferencias(request)
    niveles_validos = ['todos'] + [valor for valor, _ in Profesional.NIVELES]
    nivel_guardado = request.COOKIES.get(COOKIE_NIVEL, 'todos') if usar_cookie else 'todos'
    nivel_filtro = request.GET.get('nivel') or nivel_guardado
    if nivel_filtro not in niveles_validos:
        nivel_filtro = 'todos'
    categoria = get_object_or_404(Categoria, slug=categoria_slug)

    profesionales = Profesional.objects.filter(
        fichas__servicio__categoria=categoria
    ).distinct()

    # --- Condicional (if): solo filtramos por nivel si no es "todos" ---
    if nivel_filtro != 'todos':
        profesionales = profesionales.filter(nivel=nivel_filtro)

    contexto = {
        'profesionales': profesionales,
        'servicios': categoria.servicios.all(),
        'categoria_slug': categoria_slug,
        'nombre_categoria': categoria.nombre,
        'nivel_filtro': nivel_filtro,
        'niveles': Profesional.NIVELES,
        'total_encontrados': profesionales.count(),
    }
    respuesta = render(request, 'marketplace/profesionales.html', contexto)
    if usar_cookie and 'nivel' in request.GET:
        # Preferencia (no es un dato sensible): dura 30 días en el navegador.
        respuesta.set_cookie(
            COOKIE_NIVEL, nivel_filtro, max_age=cookies.DURACION_NIVEL,
            httponly=True, samesite='Lax',
        )
    return respuesta


def detalle_servicio(request, servicio_id):
    """
    Vista 4: un servicio con todas las fichas (profesionales) entre
    las que se puede elegir para ese mismo servicio.
    """
    servicio = get_object_or_404(Servicio, pk=servicio_id)
    fichas = FichaServicio.objects.filter(
        servicio=servicio, disponible=True
    ).select_related('profesional')

    contexto = {
        'servicio': servicio,
        'fichas': fichas,
        'total_fichas': fichas.count(),
    }
    return render(request, 'marketplace/servicio.html', contexto)


def detalle_profesional(request, pk):
    """
    Vista 5: perfil público de un profesional con los servicios que ofrece.
    Desde aquí un cliente puede solicitar cualquiera de sus servicios.
    """
    profesional = get_object_or_404(Profesional, pk=pk)
    fichas = profesional.fichas.filter(disponible=True).select_related('servicio__categoria')

    contexto = {'profesional': profesional, 'fichas': fichas}
    return render(request, 'marketplace/detalle_profesional.html', contexto)


def preferencias_cookies(request):
    """
    Página y formulario del aviso de cookies.
    GET explica cada cookie; POST guarda qué cookies acepta el usuario.
    """
    if request.method == 'POST':
        if 'aceptar_todas' in request.POST:
            necesarias, preferencias = True, True
        elif 'solo_necesarias' in request.POST:
            necesarias, preferencias = True, False
        else:  # "Guardar selección": lo que marcó en las casillas
            necesarias = request.POST.get('necesarias') == 'si'
            preferencias = request.POST.get('preferencias') == 'si'

        # Vuelve a la página donde estaba (solo rutas de este mismo sitio).
        siguiente = request.POST.get('next', '')
        if not url_has_allowed_host_and_scheme(
            siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            siguiente = 'lista_servicios'
        respuesta = redirect(siguiente)

        respuesta.set_cookie(
            cookies.COOKIE_CONSENTIMIENTO, cookies.valor_consentimiento(necesarias, preferencias),
            max_age=cookies.DURACION_CONSENTIMIENTO, httponly=True, samesite='Lax',
        )
        if not preferencias:
            # Si retira el permiso, borramos la cookie de preferencias que ya tuviera.
            respuesta.delete_cookie(COOKIE_NIVEL, samesite='Lax')
        if not necesarias:
            # Sin cookies necesarias no hay sesión: se cierra la que hubiera y se
            # borran sus datos del servidor (Django también borra la cookie sessionid).
            request.session.flush()

        if necesarias and preferencias:
            texto = 'aceptaste todas las cookies.'
        elif necesarias:
            texto = 'solo usaremos las cookies necesarias.'
        elif preferencias:
            texto = 'solo usaremos la cookie de preferencias. Sin las necesarias no podrás registrarte ni iniciar sesión.'
        else:
            texto = 'rechazaste las cookies. Sin las necesarias no podrás registrarte ni iniciar sesión.'
        messages.success(request, f'Guardamos tu elección: {texto}')
        return respuesta

    return render(request, 'marketplace/cookies.html', {'cookies_del_sitio': cookies.COOKIES_DEL_SITIO})
