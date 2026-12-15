from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Categoria, Servicio, Profesional, FichaServicio, Registro, Solicitud

CLAVE = 'Skilly-Clave-2026'


def crear_registro(tipo, email, nombre='Luis', profesional=None):
    """Crea una cuenta con contraseña ya encriptada."""
    registro = Registro(tipo_usuario=tipo, nombre=nombre, email=email, profesional=profesional)
    registro.set_password(CLAVE)
    registro.save()
    return registro


class BaseTests(TestCase):
    """Datos comunes: una categoría, un servicio, un profesional y su ficha."""

    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre='Electricidad', slug='electricidad', icono='🔧')
        cls.servicio = Servicio.objects.create(categoria=cls.categoria, nombre='Instalación eléctrica')
        cls.servicio2 = Servicio.objects.create(categoria=cls.categoria, nombre='Reparación de enchufes')
        cls.profesional = Profesional.objects.create(
            nombre='Ana Pérez', especialidad='Electricista', ciudad='Santiago', tags='Instalaciones'
        )
        cls.ficha = FichaServicio.objects.create(
            servicio=cls.servicio, profesional=cls.profesional, precio_referencial=25000
        )

    def entrar(self, registro):
        """Inicia la sesión pública de un Registro sin pasar por el formulario."""
        sesion = self.client.session
        sesion['registro_id'] = registro.pk
        sesion.save()

    def captcha(self, url):
        """Abre un login y devuelve la respuesta del captcha guardada en la sesión."""
        self.client.get(url)
        return self.client.session['captcha_respuesta']


# ---------------------------------------------------------------------------
# Panel de gestión (/gestion/, solo personal administrativo)
# ---------------------------------------------------------------------------

class CrudTests(BaseTests):
    """Prueba el CRUD de /gestion/ contra la base de datos de pruebas (test_skilly)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Superusuario: tiene todos los permisos del panel (como el 'admin' real).
        cls.admin = User.objects.create_superuser('admin', 'admin@correo.cl', 'clave-de-prueba')

    def setUp(self):
        self.client.force_login(self.admin)

    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse('categoria_lista'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('gestion_ingresar'), respuesta.url)

    def test_personal_ingresa_al_panel_por_su_login(self):
        self.client.logout()
        url = reverse('gestion_ingresar')
        respuesta = self.client.post(url, {
            'username': 'admin', 'password': 'clave-de-prueba', 'captcha': self.captcha(url),
        })
        self.assertRedirects(respuesta, reverse('gestion'))

    def test_login_del_panel_exige_el_captcha(self):
        self.client.logout()
        url = reverse('gestion_ingresar')
        correcta = self.captcha(url)
        respuesta = self.client.post(url, {
            'username': 'admin', 'password': 'clave-de-prueba', 'captcha': correcta + 1,
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'La respuesta de verificación no es correcta')
        self.assertEqual(self.client.get(reverse('gestion')).status_code, 302)

    def test_login_del_panel_rechaza_a_quien_no_es_personal(self):
        self.client.logout()
        User.objects.create_user('visita', password='clave-de-prueba')
        url = reverse('gestion_ingresar')
        respuesta = self.client.post(url, {
            'username': 'visita', 'password': 'clave-de-prueba', 'captcha': self.captcha(url),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.context['form'].is_valid())
        self.assertEqual(self.client.get(reverse('gestion')).status_code, 302)

    def test_editar_y_crear_usuario_piden_confirmacion(self):
        editar = self.client.get(reverse('categoria_editar', args=[self.categoria.pk]))
        self.assertContains(editar, 'data-confirmar="¿Guardar los cambios?"')
        crear_usuario = self.client.get(reverse('registro_crear'))
        self.assertContains(crear_usuario, 'data-confirmar="¿Confirmas que quieres crear este usuario?"')
        self.assertNotContains(self.client.get(reverse('categoria_crear')), 'data-confirmar=')

    def test_todas_las_listas_cargan(self):
        for nombre in ['gestion', 'categoria_lista', 'servicio_lista', 'profesional_lista',
                       'ficha_lista', 'registro_lista', 'solicitud_lista']:
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 200, nombre)

    def test_cerrar_sesion_de_gestion_vuelve_al_inicio(self):
        respuesta = self.client.post(reverse('gestion_salir'))
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertEqual(self.client.get(reverse('categoria_lista')).status_code, 302)

    def test_crear_categoria_genera_slug(self):
        respuesta = self.client.post(reverse('categoria_crear'), {'nombre': 'Cuidado de Mascotas', 'icono': '🐾'})
        self.assertRedirects(respuesta, reverse('categoria_lista'))
        self.assertTrue(Categoria.objects.filter(slug='cuidado-de-mascotas', icono='🐾').exists())

    def test_servicio_duplicado_en_la_misma_categoria_no_se_guarda(self):
        respuesta = self.client.post(reverse('servicio_crear'), {
            'categoria': self.categoria.pk, 'nombre': 'Instalación eléctrica',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Servicio.objects.count(), 2)

    def test_editar_profesional(self):
        url = reverse('profesional_editar', args=[self.profesional.pk])
        respuesta = self.client.post(url, {
            'nombre': 'Ana Pérez', 'especialidad': 'Electricista', 'ciudad': 'Valparaíso',
            'nivel': 'avanzado', 'calificacion': '4.5', 'numero_resenas': 10, 'tags': 'Instalaciones',
        })
        self.assertRedirects(respuesta, reverse('profesional_lista'))
        self.profesional.refresh_from_db()
        self.assertEqual(self.profesional.ciudad, 'Valparaíso')
        self.assertEqual(self.profesional.nivel, 'avanzado')

    def test_calificacion_fuera_de_rango_no_se_guarda(self):
        url = reverse('profesional_editar', args=[self.profesional.pk])
        respuesta = self.client.post(url, {
            'nombre': 'Ana Pérez', 'especialidad': 'Electricista', 'ciudad': 'Santiago',
            'nivel': 'avanzado', 'calificacion': '7.0', 'numero_resenas': 10, 'tags': 'Instalaciones',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.profesional.refresh_from_db()
        self.assertEqual(str(self.profesional.calificacion), '5.0')

    def test_eliminar_servicio_borra_sus_fichas(self):
        respuesta = self.client.post(reverse('servicio_eliminar', args=[self.servicio.pk]))
        self.assertRedirects(respuesta, reverse('servicio_lista'))
        self.assertFalse(Servicio.objects.filter(pk=self.servicio.pk).exists())
        self.assertFalse(FichaServicio.objects.exists())

    def test_no_se_elimina_ficha_con_solicitudes(self):
        cliente = crear_registro('cliente', 'luis@correo.cl')
        Solicitud.objects.create(cliente=cliente, ficha=self.ficha)
        respuesta = self.client.post(reverse('ficha_eliminar', args=[self.ficha.pk]))
        self.assertRedirects(respuesta, reverse('ficha_lista'))
        self.assertTrue(FichaServicio.objects.filter(pk=self.ficha.pk).exists())

    def test_registro_guarda_password_encriptada_y_la_mantiene_al_editar(self):
        datos = {'tipo_usuario': 'cliente', 'nombre': 'Luis', 'email': 'Luis@Correo.cl', 'nueva_password': CLAVE}
        self.client.post(reverse('registro_crear'), datos)
        registro = Registro.objects.get(email='luis@correo.cl')   # el correo se guarda en minúsculas
        self.assertTrue(check_password(CLAVE, registro.password))

        datos.update({'ciudad': 'Concepción', 'nueva_password': ''})
        self.client.post(reverse('registro_editar', args=[registro.pk]), datos)
        registro.refresh_from_db()
        self.assertEqual(registro.ciudad, 'Concepción')
        self.assertTrue(check_password(CLAVE, registro.password))

    def test_registro_rechaza_password_debil_y_correo_repetido(self):
        crear_registro('cliente', 'luis@correo.cl')
        datos = {'tipo_usuario': 'cliente', 'nombre': 'Otro', 'email': 'luis@correo.cl', 'nueva_password': CLAVE}
        self.client.post(reverse('registro_crear'), datos)
        self.assertEqual(Registro.objects.count(), 1)           # correo repetido

        datos.update({'email': 'otro@correo.cl', 'nueva_password': '12345678'})
        self.client.post(reverse('registro_crear'), datos)
        self.assertEqual(Registro.objects.count(), 1)           # contraseña débil

    def test_crear_y_cambiar_estado_de_solicitud(self):
        cliente = crear_registro('cliente', 'luis@correo.cl')
        self.client.post(reverse('solicitud_crear'), {
            'cliente': cliente.pk, 'ficha': self.ficha.pk, 'estado': 'pendiente',
        })
        solicitud = Solicitud.objects.get()
        self.client.post(reverse('solicitud_editar', args=[solicitud.pk]), {
            'cliente': cliente.pk, 'ficha': self.ficha.pk, 'estado': 'aceptada',
        })
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, 'aceptada')

    def test_listas_paginan_y_buscan(self):
        for i in range(12):
            Categoria.objects.create(nombre=f'Categoría {i:02d}', slug=f'cat-{i}')
        pagina1 = self.client.get(reverse('categoria_lista'))
        self.assertEqual(len(pagina1.context['page_obj']), 10)
        pagina2 = self.client.get(reverse('categoria_lista'), {'page': 2})
        self.assertEqual(len(pagina2.context['page_obj']), 3)    # 13 categorías en total

        busqueda = self.client.get(reverse('categoria_lista'), {'q': 'Categoría 07'})
        self.assertEqual(busqueda.context['page_obj'].paginator.count, 1)


class ValidacionesDeModeloTests(BaseTests):
    def test_calificacion_se_valida_en_el_modelo(self):
        self.profesional.calificacion = 7
        with self.assertRaises(ValidationError):
            self.profesional.full_clean()


# ---------------------------------------------------------------------------
# Cuentas públicas: registro, ingreso y salida
# ---------------------------------------------------------------------------

class CuentaTests(BaseTests):
    def datos_cliente(self, **extra):
        datos = {
            'tipo_usuario': 'cliente', 'nombre': 'Luis', 'email': 'luis@correo.cl',
            'clave': CLAVE, 'ciudad': 'Santiago', 'servicio_solicitado': 'Necesito un electricista',
        }
        datos.update(extra)
        return datos

    def test_registro_de_cliente_crea_cuenta_y_abre_sesion(self):
        respuesta = self.client.post(reverse('inicio'), self.datos_cliente())
        self.assertRedirects(respuesta, reverse('lista_servicios'))
        registro = Registro.objects.get(email='luis@correo.cl')
        self.assertEqual(registro.tipo_usuario, 'cliente')
        self.assertTrue(check_password(CLAVE, registro.password))
        self.assertEqual(self.client.session['registro_id'], registro.pk)

    def test_registro_de_profesional_lleva_a_completar_el_perfil(self):
        respuesta = self.client.post(reverse('inicio'), {
            'tipo_usuario': 'profesional', 'nombre': 'Pedro', 'apellido': 'Soto',
            'email': 'pedro@correo.cl', 'clave': CLAVE,
        })
        self.assertRedirects(respuesta, reverse('mi_perfil'))
        self.assertEqual(Registro.objects.get().tipo_usuario, 'profesional')

    def test_correo_repetido_no_crea_otra_cuenta(self):
        crear_registro('cliente', 'luis@correo.cl')
        respuesta = self.client.post(reverse('inicio'), self.datos_cliente(email='LUIS@correo.cl'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una cuenta con este correo')
        self.assertEqual(Registro.objects.count(), 1)

    def test_contrasena_debil_se_rechaza_y_se_conservan_los_datos(self):
        respuesta = self.client.post(reverse('inicio'), self.datos_cliente(clave='12345678'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Registro.objects.exists())
        self.assertContains(respuesta, 'value="luis@correo.cl"')   # no pierde lo escrito

    def test_ingresar_con_clave_correcta_y_incorrecta(self):
        registro = crear_registro('cliente', 'luis@correo.cl')

        url = reverse('ingresar')
        mal = self.client.post(url, {
            'email': 'luis@correo.cl', 'clave': 'otra-clave', 'captcha': self.captcha(url),
        })
        self.assertEqual(mal.status_code, 200)
        self.assertContains(mal, 'Correo o contraseña incorrectos')
        self.assertNotIn('registro_id', self.client.session)

        # Cada intento trae una pregunta nueva: se usa la que quedó en la sesión.
        bien = self.client.post(url, {
            'email': 'LUIS@correo.cl', 'clave': CLAVE, 'captcha': self.client.session['captcha_respuesta'],
        })
        self.assertRedirects(bien, reverse('lista_servicios'))
        self.assertEqual(self.client.session['registro_id'], registro.pk)

    def test_ingresar_no_redirige_a_sitios_externos(self):
        crear_registro('cliente', 'luis@correo.cl')
        url = reverse('ingresar')
        respuesta = self.client.post(url, {
            'email': 'luis@correo.cl', 'clave': CLAVE, 'next': 'https://sitio-malo.com/',
            'captcha': self.captcha(url),
        })
        self.assertRedirects(respuesta, reverse('lista_servicios'))

    def test_ingresar_exige_el_captcha(self):
        crear_registro('cliente', 'luis@correo.cl')
        url = reverse('ingresar')
        correcta = self.captcha(url)
        sin_captcha = self.client.post(url, {'email': 'luis@correo.cl', 'clave': CLAVE})
        self.assertEqual(sin_captcha.status_code, 200)
        self.assertNotIn('registro_id', self.client.session)
        malo = self.client.post(url, {
            'email': 'luis@correo.cl', 'clave': CLAVE, 'captcha': correcta + 100,
        })
        self.assertContains(malo, 'La respuesta de verificación no es correcta')
        self.assertNotIn('registro_id', self.client.session)

    def test_registro_publico_pide_confirmacion(self):
        self.assertContains(self.client.get(reverse('inicio')), 'data-confirmar=')

    def test_salir_cierra_la_sesion_solo_por_post(self):
        registro = crear_registro('cliente', 'luis@correo.cl')
        self.entrar(registro)
        self.assertEqual(self.client.get(reverse('salir')).status_code, 405)
        self.client.post(reverse('salir'))
        self.assertNotIn('registro_id', self.client.session)

    def test_navbar_cambia_segun_la_sesion(self):
        self.assertContains(self.client.get(reverse('lista_servicios')), 'Registrarse')
        self.assertNotContains(self.client.get(reverse('lista_servicios')), 'Gestión</a>')
        self.entrar(crear_registro('cliente', 'luis@correo.cl'))
        pagina = self.client.get(reverse('lista_servicios'))
        self.assertContains(pagina, 'Salir (Luis)')
        self.assertContains(pagina, 'Mis solicitudes')


# ---------------------------------------------------------------------------
# Páginas públicas: los botones ahora llevan a algún lado
# ---------------------------------------------------------------------------

class PaginasPublicasTests(BaseTests):
    def test_detalle_de_profesional_muestra_sus_servicios(self):
        respuesta = self.client.get(reverse('detalle_profesional', args=[self.profesional.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Instalación eléctrica')
        self.assertContains(respuesta, reverse('solicitar_ficha', args=[self.ficha.pk]))

    def test_botones_de_las_tarjetas_son_enlaces_funcionales(self):
        lista = self.client.get(reverse('profesionales_categoria', args=['electricidad']))
        self.assertContains(lista, reverse('detalle_profesional', args=[self.profesional.pk]))
        servicio = self.client.get(reverse('detalle_servicio', args=[self.servicio.pk]))
        self.assertContains(servicio, reverse('solicitar_ficha', args=[self.ficha.pk]))

    def test_filtro_de_nivel_se_guarda_en_una_cookie(self):
        self.client.cookies['consentimiento_cookies'] = 'necesarias-si_preferencias-si'
        url = reverse('profesionales_categoria', args=['electricidad'])
        respuesta = self.client.get(url, {'nivel': 'avanzado'})
        cookie = respuesta.cookies['nivel_preferido']
        self.assertEqual(cookie.value, 'avanzado')
        self.assertTrue(cookie['httponly'])
        # Al volver sin ?nivel= se usa el nivel guardado en la cookie.
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.context['nivel_filtro'], 'avanzado')

    def test_cookie_de_nivel_alterada_se_ignora(self):
        self.client.cookies['consentimiento_cookies'] = 'necesarias-si_preferencias-si'
        self.client.cookies['nivel_preferido'] = 'nivel-inventado'
        respuesta = self.client.get(reverse('profesionales_categoria', args=['electricidad']))
        self.assertEqual(respuesta.context['nivel_filtro'], 'todos')
        self.assertContains(respuesta, 'Ana Pérez')


class AvisoCookiesTests(BaseTests):
    """Aviso de cookies: el usuario elige si permite la cookie de preferencias."""

    def test_sin_decidir_se_muestra_el_aviso(self):
        respuesta = self.client.get(reverse('lista_servicios'))
        self.assertContains(respuesta, 'Skilly usa cookies')
        self.assertContains(respuesta, 'Aceptar todas')

    def test_sin_permiso_no_se_crea_la_cookie_de_preferencias(self):
        url = reverse('profesionales_categoria', args=['electricidad'])
        respuesta = self.client.get(url, {'nivel': 'avanzado'})
        self.assertNotIn('nivel_preferido', respuesta.cookies)
        # Solo necesarias: tampoco se crea, y una que ya existiera no se lee.
        self.client.cookies['consentimiento_cookies'] = 'necesarias-si_preferencias-no'
        self.client.cookies['nivel_preferido'] = 'avanzado'
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.context['nivel_filtro'], 'todos')

    def test_aceptar_todas_guarda_el_consentimiento(self):
        respuesta = self.client.post(reverse('preferencias_cookies'), {
            'aceptar_todas': '', 'next': reverse('lista_servicios'),
        })
        self.assertRedirects(respuesta, reverse('lista_servicios'))
        self.assertEqual(respuesta.cookies['consentimiento_cookies'].value, 'necesarias-si_preferencias-si')
        self.assertNotContains(self.client.get(reverse('lista_servicios')), 'Skilly usa cookies')

    def test_guardar_seleccion_respeta_las_casillas(self):
        url = reverse('preferencias_cookies')
        casos = [
            ({'necesarias': 'si', 'preferencias': 'si'}, 'necesarias-si_preferencias-si'),
            ({'necesarias': 'si'}, 'necesarias-si_preferencias-no'),
            ({'preferencias': 'si'}, 'necesarias-no_preferencias-si'),
            ({}, 'necesarias-no_preferencias-no'),
        ]
        for casillas, esperado in casos:
            respuesta = self.client.post(url, {'guardar': '', **casillas})
            self.assertEqual(respuesta.cookies['consentimiento_cookies'].value, esperado)

    def test_sin_cookies_necesarias_no_se_puede_ingresar_ni_registrar(self):
        self.client.cookies['consentimiento_cookies'] = 'necesarias-no_preferencias-si'
        for url in (reverse('ingresar'), reverse('gestion_ingresar')):
            respuesta = self.client.get(url)
            self.assertRedirects(respuesta, reverse('preferencias_cookies'))
        registro = self.client.post(reverse('inicio'), {
            'tipo_usuario': 'cliente', 'nombre': 'Luis', 'email': 'luis@correo.cl', 'clave': CLAVE,
        })
        self.assertRedirects(registro, reverse('preferencias_cookies'))
        self.assertFalse(Registro.objects.filter(email='luis@correo.cl').exists())
        # El catálogo se sigue pudiendo ver.
        self.assertEqual(self.client.get(reverse('lista_servicios')).status_code, 200)

    def test_rechazar_las_necesarias_cierra_la_sesion(self):
        registro = crear_registro('cliente', 'luis@correo.cl')
        self.entrar(registro)
        self.client.post(reverse('preferencias_cookies'), {'guardar': '', 'preferencias': 'si'})
        self.assertNotIn('registro_id', self.client.session)

    def test_solo_necesarias_borra_la_cookie_de_preferencias(self):
        self.client.cookies['nivel_preferido'] = 'avanzado'
        respuesta = self.client.post(reverse('preferencias_cookies'), {'solo_necesarias': ''})
        self.assertEqual(respuesta.cookies['consentimiento_cookies'].value, 'necesarias-si_preferencias-no')
        self.assertEqual(respuesta.cookies['nivel_preferido'].value, '')  # borrada

    def test_no_redirige_a_sitios_externos(self):
        respuesta = self.client.post(reverse('preferencias_cookies'), {
            'aceptar_todas': '', 'next': 'https://sitio-malo.com/',
        })
        self.assertRedirects(respuesta, reverse('lista_servicios'))

    def test_pagina_de_cookies_explica_cada_cookie(self):
        respuesta = self.client.get(reverse('preferencias_cookies'))
        for nombre in ('sessionid', 'csrftoken', 'consentimiento_cookies', 'nivel_preferido'):
            self.assertContains(respuesta, nombre)
        self.assertNotContains(respuesta, 'Skilly usa cookies')  # el aviso no se repite aquí

    def test_consentimiento_alterado_se_ignora(self):
        self.client.cookies['consentimiento_cookies'] = 'cualquier-cosa'
        self.assertContains(self.client.get(reverse('lista_servicios')), 'Skilly usa cookies')


# ---------------------------------------------------------------------------
# Flujo del cliente: CRUD de sus solicitudes
# ---------------------------------------------------------------------------

class FlujoClienteTests(BaseTests):
    def setUp(self):
        self.cliente = crear_registro('cliente', 'luis@correo.cl')
        self.otro = crear_registro('cliente', 'otro@correo.cl', nombre='Otro')

    def test_solicitar_sin_sesion_pide_ingresar(self):
        respuesta = self.client.get(reverse('solicitar_ficha', args=[self.ficha.pk]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.url.startswith(reverse('ingresar')))

    def test_cliente_crea_solicitud(self):
        self.entrar(self.cliente)
        url = reverse('solicitar_ficha', args=[self.ficha.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, {'mensaje': 'Necesito cambiar un tablero'})
        self.assertRedirects(respuesta, reverse('mis_solicitudes'))
        solicitud = Solicitud.objects.get()
        self.assertEqual(solicitud.cliente, self.cliente)   # lo fija el servidor
        self.assertEqual(solicitud.ficha, self.ficha)
        self.assertEqual(solicitud.estado, 'pendiente')

    def test_no_se_duplican_solicitudes_pendientes(self):
        self.entrar(self.cliente)
        url = reverse('solicitar_ficha', args=[self.ficha.pk])
        self.client.post(url, {'mensaje': 'Primera'})
        self.client.post(url, {'mensaje': 'Segunda'})
        self.assertEqual(Solicitud.objects.count(), 1)

    def test_ficha_no_disponible_no_se_puede_solicitar(self):
        self.ficha.disponible = False
        self.ficha.save()
        self.entrar(self.cliente)
        respuesta = self.client.get(reverse('solicitar_ficha', args=[self.ficha.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_profesional_no_puede_solicitar(self):
        profesional = crear_registro('profesional', 'pro@correo.cl', nombre='Pro')
        self.entrar(profesional)
        respuesta = self.client.get(reverse('solicitar_ficha', args=[self.ficha.pk]))
        self.assertRedirects(respuesta, reverse('lista_servicios'))

    def test_cliente_ve_solo_sus_solicitudes(self):
        Solicitud.objects.create(cliente=self.cliente, ficha=self.ficha, mensaje='Mía')
        Solicitud.objects.create(cliente=self.otro, ficha=self.ficha, mensaje='Ajena')
        self.entrar(self.cliente)
        respuesta = self.client.get(reverse('mis_solicitudes'))
        self.assertContains(respuesta, 'Mía')
        self.assertNotContains(respuesta, 'Ajena')

    def test_cliente_edita_mensaje_mientras_esta_pendiente(self):
        solicitud = Solicitud.objects.create(cliente=self.cliente, ficha=self.ficha, mensaje='Antes')
        self.entrar(self.cliente)
        url = reverse('solicitud_mia_editar', args=[solicitud.pk])
        self.assertRedirects(self.client.post(url, {'mensaje': 'Después'}), reverse('mis_solicitudes'))
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.mensaje, 'Después')

        solicitud.estado = 'aceptada'
        solicitud.save()
        self.client.post(url, {'mensaje': 'Tarde'})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.mensaje, 'Después')       # ya no se puede editar

    def test_cliente_cancela_su_solicitud_pendiente(self):
        solicitud = Solicitud.objects.create(cliente=self.cliente, ficha=self.ficha)
        self.entrar(self.cliente)
        url = reverse('solicitud_mia_cancelar', args=[solicitud.pk])
        self.assertEqual(self.client.get(url).status_code, 200)    # pide confirmación
        self.assertTrue(Solicitud.objects.exists())
        self.client.post(url)
        self.assertFalse(Solicitud.objects.exists())

    def test_no_se_pueden_tocar_solicitudes_de_otro_cliente(self):
        ajena = Solicitud.objects.create(cliente=self.otro, ficha=self.ficha)
        self.entrar(self.cliente)
        self.assertEqual(self.client.get(reverse('solicitud_mia_editar', args=[ajena.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('solicitud_mia_cancelar', args=[ajena.pk])).status_code, 404)
        self.assertTrue(Solicitud.objects.filter(pk=ajena.pk).exists())


# ---------------------------------------------------------------------------
# Flujo del profesional: perfil, servicios y respuesta a solicitudes
# ---------------------------------------------------------------------------

class FlujoProfesionalTests(BaseTests):
    def setUp(self):
        self.registro = crear_registro('profesional', 'pro@correo.cl', nombre='Pro')
        self.entrar(self.registro)

    def datos_perfil(self, **extra):
        datos = {
            'nombre': 'Pro Soto', 'especialidad': 'Gasfiter', 'ciudad': 'Santiago',
            'tags': 'Urgencias, Instalaciones',
        }
        datos.update(extra)
        return datos

    def crear_perfil(self):
        self.client.post(reverse('mi_perfil'), self.datos_perfil())
        self.registro.refresh_from_db()
        return self.registro.profesional

    def test_sin_perfil_se_redirige_a_crearlo(self):
        self.assertRedirects(self.client.get(reverse('mis_servicios')), reverse('mi_perfil'))

    def test_crear_perfil_lo_enlaza_con_la_cuenta_y_aparece_en_el_marketplace(self):
        respuesta = self.client.post(reverse('mi_perfil'), self.datos_perfil())
        self.assertRedirects(respuesta, reverse('mis_servicios'))
        self.registro.refresh_from_db()
        perfil = self.registro.profesional
        self.assertEqual(perfil.especialidad, 'Gasfiter')
        self.assertEqual(perfil.nivel, 'emergente')          # no se lo puede asignar él mismo
        self.assertEqual(self.client.get(reverse('detalle_profesional', args=[perfil.pk])).status_code, 200)

    def test_no_puede_cambiar_su_nivel_ni_calificacion(self):
        perfil = self.crear_perfil()
        self.client.post(reverse('mi_perfil'), self.datos_perfil(nivel='innovador', calificacion='5.0', numero_resenas=999))
        perfil.refresh_from_db()
        self.assertEqual(perfil.nivel, 'emergente')
        self.assertEqual(perfil.numero_resenas, 0)

    def test_editar_perfil(self):
        perfil = self.crear_perfil()
        self.client.post(reverse('mi_perfil'), self.datos_perfil(ciudad='Temuco'))
        perfil.refresh_from_db()
        self.assertEqual(perfil.ciudad, 'Temuco')

    def test_crud_de_mis_servicios(self):
        perfil = self.crear_perfil()

        # CREATE
        respuesta = self.client.post(reverse('mi_servicio_crear'), {
            'servicio': self.servicio.pk, 'precio_referencial': 30000, 'descripcion': 'Con garantía', 'disponible': 'on',
        })
        self.assertRedirects(respuesta, reverse('mis_servicios'))
        ficha = FichaServicio.objects.get(profesional=perfil)

        # READ
        self.assertContains(self.client.get(reverse('mis_servicios')), 'Instalación eléctrica')

        # UPDATE
        self.client.post(reverse('mi_servicio_editar', args=[ficha.pk]), {
            'servicio': self.servicio.pk, 'precio_referencial': 35000, 'descripcion': 'Con garantía',
        })
        ficha.refresh_from_db()
        self.assertEqual(ficha.precio_referencial, 35000)
        self.assertFalse(ficha.disponible)                    # el checkbox no venía marcado

        # DELETE
        self.client.post(reverse('mi_servicio_eliminar', args=[ficha.pk]))
        self.assertFalse(FichaServicio.objects.filter(pk=ficha.pk).exists())

    def test_no_se_repite_el_mismo_servicio(self):
        self.crear_perfil()
        datos = {'servicio': self.servicio.pk, 'precio_referencial': 30000}
        self.client.post(reverse('mi_servicio_crear'), datos)
        respuesta = self.client.post(reverse('mi_servicio_crear'), datos)
        self.assertEqual(respuesta.status_code, 200)          # vuelve al formulario con el error
        self.assertContains(respuesta, 'Ya ofreces este servicio')
        self.assertEqual(FichaServicio.objects.filter(profesional=self.registro.profesional).count(), 1)

    def test_no_se_pueden_tocar_fichas_de_otro_profesional(self):
        self.crear_perfil()
        self.assertEqual(self.client.get(reverse('mi_servicio_editar', args=[self.ficha.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('mi_servicio_eliminar', args=[self.ficha.pk])).status_code, 404)
        self.assertTrue(FichaServicio.objects.filter(pk=self.ficha.pk).exists())

    def test_ficha_con_solicitudes_no_se_elimina(self):
        perfil = self.crear_perfil()
        ficha = FichaServicio.objects.create(servicio=self.servicio, profesional=perfil)
        cliente = crear_registro('cliente', 'luis@correo.cl')
        Solicitud.objects.create(cliente=cliente, ficha=ficha)
        self.client.post(reverse('mi_servicio_eliminar', args=[ficha.pk]))
        self.assertTrue(FichaServicio.objects.filter(pk=ficha.pk).exists())

    def test_profesional_responde_solicitudes(self):
        perfil = self.crear_perfil()
        ficha = FichaServicio.objects.create(servicio=self.servicio, profesional=perfil)
        cliente = crear_registro('cliente', 'luis@correo.cl')
        solicitud = Solicitud.objects.create(cliente=cliente, ficha=ficha, mensaje='Hola')
        url = reverse('solicitud_estado', args=[solicitud.pk])

        self.assertContains(self.client.get(reverse('mis_solicitudes')), 'Hola')

        self.client.post(url, {'estado': 'finalizada'})      # saltarse pasos no vale
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, 'pendiente')

        self.client.post(url, {'estado': 'aceptada'})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, 'aceptada')
        self.assertContains(self.client.get(reverse('mis_solicitudes')), 'luis@correo.cl')  # ya ve el contacto

        self.client.post(url, {'estado': 'finalizada'})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, 'finalizada')

    def test_no_responde_solicitudes_de_otro_profesional(self):
        self.crear_perfil()
        cliente = crear_registro('cliente', 'luis@correo.cl')
        ajena = Solicitud.objects.create(cliente=cliente, ficha=self.ficha)
        respuesta = self.client.post(reverse('solicitud_estado', args=[ajena.pk]), {'estado': 'aceptada'})
        self.assertEqual(respuesta.status_code, 404)
        ajena.refresh_from_db()
        self.assertEqual(ajena.estado, 'pendiente')

    def test_cliente_no_entra_a_secciones_de_profesional(self):
        cliente = crear_registro('cliente', 'luis@correo.cl')
        self.entrar(cliente)
        for nombre in ['mi_perfil', 'mis_servicios', 'mi_servicio_crear']:
            respuesta = self.client.get(reverse(nombre))
            self.assertRedirects(respuesta, reverse('lista_servicios'), msg_prefix=nombre)


# ---------------------------------------------------------------------------
# Autenticación nativa de Django para las cuentas públicas
# ---------------------------------------------------------------------------

class AutenticacionNativaTests(BaseTests):
    """El ingreso público usa login()/logout() de django.contrib.auth (auth.User)."""

    def ingresar(self, registro):
        url = reverse('ingresar')
        return self.client.post(url, {
            'email': registro.email, 'clave': CLAVE, 'captcha': self.captcha(url),
        })

    def test_ingresar_abre_la_sesion_nativa_de_django(self):
        registro = crear_registro('cliente', 'luis@correo.cl')
        self.ingresar(registro)
        registro.refresh_from_db()
        self.assertIsNotNone(registro.usuario)
        self.assertFalse(registro.usuario.is_staff)
        self.assertEqual(int(self.client.session['_auth_user_id']), registro.usuario.pk)

    def test_salir_cierra_la_sesion_nativa(self):
        self.ingresar(crear_registro('cliente', 'luis@correo.cl'))
        self.client.post(reverse('salir'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertNotIn('registro_id', self.client.session)

    def test_cuenta_publica_no_entra_al_panel_de_gestion(self):
        self.ingresar(crear_registro('cliente', 'luis@correo.cl'))
        respuesta = self.client.get(reverse('gestion'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('gestion_ingresar'), respuesta['Location'])

    def test_borrar_la_cuenta_borra_su_usuario_de_django(self):
        registro = crear_registro('cliente', 'luis@correo.cl')
        self.ingresar(registro)
        registro.refresh_from_db()
        usuario_pk = registro.usuario.pk
        registro.delete()
        self.assertFalse(User.objects.filter(pk=usuario_pk).exists())


# ---------------------------------------------------------------------------
# Django Admin: búsquedas y filtros
# ---------------------------------------------------------------------------

class AdminTests(BaseTests):
    def test_busqueda_del_admin_de_profesionales(self):
        super_usuario = User.objects.create_superuser('root', 'root@correo.cl', 'clave-de-prueba-123')
        self.client.force_login(super_usuario)
        url = reverse('admin:marketplace_profesional_changelist')
        self.assertContains(self.client.get(url, {'q': 'Ana'}), 'Ana Pérez')
        self.assertNotContains(self.client.get(url, {'q': 'zzzz'}), 'Ana Pérez')


# ---------------------------------------------------------------------------
# Permisos nativos de Django en el panel /gestion/ (privilegios diferenciados)
# ---------------------------------------------------------------------------

class PermisosTests(BaseTests):
    def setUp(self):
        self.moderador = User.objects.create_user('moderador', password='clave-de-prueba', is_staff=True)
        self.moderador.groups.add(Group.objects.get(name='Moderadores'))
        self.client.force_login(self.moderador)

    def test_moderador_ve_las_tablas_pero_no_crea_ni_elimina(self):
        self.assertEqual(self.client.get(reverse('categoria_lista')).status_code, 200)
        self.assertEqual(self.client.get(reverse('categoria_crear')).status_code, 403)
        eliminar = reverse('categoria_eliminar', args=[self.categoria.pk])
        self.assertEqual(self.client.post(eliminar).status_code, 403)
        self.assertTrue(Categoria.objects.filter(pk=self.categoria.pk).exists())

    def test_moderador_puede_modificar_fichas(self):
        respuesta = self.client.get(reverse('ficha_editar', args=[self.ficha.pk]))
        self.assertEqual(respuesta.status_code, 200)

    def test_los_botones_dependen_de_los_permisos(self):
        lista = self.client.get(reverse('categoria_lista'))
        self.assertNotContains(lista, reverse('categoria_crear'))
        self.assertNotContains(lista, reverse('categoria_eliminar', args=[self.categoria.pk]))
        fichas = self.client.get(reverse('ficha_lista'))
        self.assertContains(fichas, reverse('ficha_editar', args=[self.ficha.pk]))

    def test_personal_sin_permisos_no_ve_tablas(self):
        sin_permisos = User.objects.create_user('nuevo', password='clave-de-prueba', is_staff=True)
        self.client.force_login(sin_permisos)
        panel = self.client.get(reverse('gestion'))
        self.assertNotContains(panel, reverse('categoria_lista'))
        respuesta = self.client.get(reverse('categoria_lista'))
        self.assertEqual(respuesta.status_code, 403)
        self.assertContains(respuesta, 'No tienes permiso para esta acción', status_code=403)

    def test_superusuario_tiene_todos_los_permisos(self):
        jefe = User.objects.create_superuser('jefe', 'jefe@correo.cl', 'clave-de-prueba-123')
        self.client.force_login(jefe)
        self.assertEqual(self.client.get(reverse('categoria_crear')).status_code, 200)
        self.assertContains(self.client.get(reverse('categoria_lista')), reverse('categoria_crear'))
