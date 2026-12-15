from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from . import views, views_crud, views_cuenta
from .cookies import requiere_cookies_necesarias
from .forms import IngresarPersonalForm

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('servicios/', views.lista_servicios, name='lista_servicios'),
    path('servicio/<int:servicio_id>/', views.detalle_servicio, name='detalle_servicio'),
    path('servicios/<str:categoria_slug>/', views.profesionales_por_categoria, name='profesionales_categoria'),
    path('profesional/<int:pk>/', views.detalle_profesional, name='detalle_profesional'),
    path('cookies/', views.preferencias_cookies, name='preferencias_cookies'),

    # --- Cuentas públicas (clientes y profesionales) ---
    path('ingresar/', views_cuenta.ingresar, name='ingresar'),
    path('salir/', views_cuenta.salir, name='salir'),

    path('ficha/<int:ficha_id>/solicitar/', views_cuenta.solicitar_ficha, name='solicitar_ficha'),
    path('cuenta/solicitudes/', views_cuenta.mis_solicitudes, name='mis_solicitudes'),
    path('cuenta/solicitudes/<int:pk>/editar/', views_cuenta.solicitud_mia_editar, name='solicitud_mia_editar'),
    path('cuenta/solicitudes/<int:pk>/cancelar/', views_cuenta.solicitud_mia_cancelar, name='solicitud_mia_cancelar'),
    path('cuenta/solicitudes/<int:pk>/estado/', views_cuenta.solicitud_estado, name='solicitud_estado'),

    path('cuenta/perfil/', views_cuenta.mi_perfil, name='mi_perfil'),
    path('cuenta/servicios/', views_cuenta.mis_servicios, name='mis_servicios'),
    path('cuenta/servicios/crear/', views_cuenta.mi_servicio_crear, name='mi_servicio_crear'),
    path('cuenta/servicios/<int:pk>/editar/', views_cuenta.mi_servicio_editar, name='mi_servicio_editar'),
    path('cuenta/servicios/<int:pk>/eliminar/', views_cuenta.mi_servicio_eliminar, name='mi_servicio_eliminar'),

    # --- CRUD (panel de gestión, solo personal administrativo) ---
    path('gestion/', views_crud.gestion, name='gestion'),
    # Login del personal con el diseño de Skilly. IngresarPersonalForm rechaza
    # a quien no sea is_staff (igual que el login de /admin/) y pide el captcha.
    path('gestion/ingresar/', requiere_cookies_necesarias(LoginView.as_view(
        template_name='marketplace/crud/ingresar.html',
        authentication_form=IngresarPersonalForm,
        next_page='gestion',
    )), name='gestion_ingresar'),
    path('gestion/salir/', LogoutView.as_view(next_page='inicio'), name='gestion_salir'),

    path('gestion/categorias/', views_crud.categoria_lista, name='categoria_lista'),
    path('gestion/categorias/crear/', views_crud.categoria_crear, name='categoria_crear'),
    path('gestion/categorias/<int:pk>/editar/', views_crud.categoria_editar, name='categoria_editar'),
    path('gestion/categorias/<int:pk>/eliminar/', views_crud.categoria_eliminar, name='categoria_eliminar'),

    path('gestion/servicios/', views_crud.servicio_lista, name='servicio_lista'),
    path('gestion/servicios/crear/', views_crud.servicio_crear, name='servicio_crear'),
    path('gestion/servicios/<int:pk>/editar/', views_crud.servicio_editar, name='servicio_editar'),
    path('gestion/servicios/<int:pk>/eliminar/', views_crud.servicio_eliminar, name='servicio_eliminar'),

    path('gestion/profesionales/', views_crud.profesional_lista, name='profesional_lista'),
    path('gestion/profesionales/crear/', views_crud.profesional_crear, name='profesional_crear'),
    path('gestion/profesionales/<int:pk>/editar/', views_crud.profesional_editar, name='profesional_editar'),
    path('gestion/profesionales/<int:pk>/eliminar/', views_crud.profesional_eliminar, name='profesional_eliminar'),

    path('gestion/fichas/', views_crud.ficha_lista, name='ficha_lista'),
    path('gestion/fichas/crear/', views_crud.ficha_crear, name='ficha_crear'),
    path('gestion/fichas/<int:pk>/editar/', views_crud.ficha_editar, name='ficha_editar'),
    path('gestion/fichas/<int:pk>/eliminar/', views_crud.ficha_eliminar, name='ficha_eliminar'),

    path('gestion/registros/', views_crud.registro_lista, name='registro_lista'),
    path('gestion/registros/crear/', views_crud.registro_crear, name='registro_crear'),
    path('gestion/registros/<int:pk>/editar/', views_crud.registro_editar, name='registro_editar'),
    path('gestion/registros/<int:pk>/eliminar/', views_crud.registro_eliminar, name='registro_eliminar'),

    path('gestion/solicitudes/', views_crud.solicitud_lista, name='solicitud_lista'),
    path('gestion/solicitudes/crear/', views_crud.solicitud_crear, name='solicitud_crear'),
    path('gestion/solicitudes/<int:pk>/editar/', views_crud.solicitud_editar, name='solicitud_editar'),
    path('gestion/solicitudes/<int:pk>/eliminar/', views_crud.solicitud_eliminar, name='solicitud_eliminar'),
]
