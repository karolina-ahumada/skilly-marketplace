# Skilly

Marketplace de servicios profesionales hecho con Django (arquitectura MVT) y MySQL.

## Cómo correrlo (MySQL)

Requisito: MySQL Server 8.0 o superior (o MariaDB 10.5 o superior) corriendo en el puerto 3306.

```bash
# 1. Crear la base de datos "skilly" y el usuario "skilly_user" (una sola vez).
#    ANTES de ejecutarlo, abre crear_base_datos.sql y reemplaza CAMBIA_ESTA_CLAVE por una
#    contraseña propia.
#    También se puede abrir el archivo en MySQL Workbench y ejecutarlo.
mysql -u root -p < crear_base_datos.sql
# (En PowerShell: Get-Content crear_base_datos.sql | mysql -u root -p)

# 2. Configuración: copia el archivo de ejemplo y escribe en MYSQL_PASSWORD la misma
#    contraseña que pusiste en el paso 1. El archivo .env no se sube a GitHub.
cp .env.example .env
# (En PowerShell: copy .env.example .env)

# 3. Entorno virtual y dependencias (Django + mysqlclient)
python -m venv venv
# En Windows: venv\Scripts\activate
pip install -r requirements.txt

# 4. Crear las tablas en MySQL
python manage.py migrate

# 5. Cargar datos de ejemplo (categorías, servicios, profesionales y fichas)
python manage.py loaddata marketplace/fixtures/datos_iniciales.json

# 6. Crear un usuario administrador (para entrar al panel /gestion/)
python manage.py createsuperuser

python manage.py runserver
```

Si ya tenías una base creada con la versión anterior, `migrate` aplica la migración
`0002` (correo único, enlace cuenta-perfil y validadores de calificación). Si hubiera
registros con el mismo correo, hay que borrarlos o corregirlos antes de migrar.

La conexión está en `DATABASES` de `skilly_project/settings.py`. Por defecto usa
la base `skilly`, el usuario `skilly_user` y el host `localhost:3306`. Se puede cambiar
sin tocar el código con las variables de entorno `MYSQL_DATABASE`, `MYSQL_USER`,
`MYSQL_HOST` y `MYSQL_PORT`, ya sea en el entorno o en el archivo `.env`. La contraseña
(`MYSQL_PASSWORD`) **no tiene valor por defecto**: si falta, el proyecto no arranca y
muestra un mensaje claro. Nunca subas tu archivo `.env` al repositorio (ya está en `.gitignore`).

### Seguridad y configuración

- `SECRET_KEY`, `DEBUG` y `ALLOWED_HOSTS` se pueden definir con las variables de entorno
  `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` y `DJANGO_ALLOWED_HOSTS`. Con `DJANGO_DEBUG=False`
  el proyecto exige una `DJANGO_SECRET_KEY` propia y marca las cookies como seguras.
- Las contraseñas se guardan con hash y se validan con los `AUTH_PASSWORD_VALIDATORS`
  (mínimo 8 caracteres, no comunes, no solo números).
- Todos los formularios llevan token CSRF; cerrar sesión solo funciona por POST.
- Cada usuario solo puede ver y modificar sus propios datos (se filtra por el dueño en cada vista).

## Cuentas públicas (clientes y profesionales)

Cualquier persona se registra en `/` como **Profesional** o como **Cliente** e ingresa en
`/ingresar/` con su correo y contraseña (la sesión guarda solo el id de su `Registro`).

| Quién | Qué hace | CRUD |
|-------|----------|------|
| Cliente | Elige un profesional y envía una solicitud (`/ficha/<id>/solicitar/`) | **C**rear |
| Cliente | Ve sus solicitudes y su estado (`/cuenta/solicitudes/`) | **R**ead |
| Cliente | Edita el mensaje mientras está pendiente | **U**pdate |
| Cliente | Cancela una solicitud pendiente | **D**elete |
| Profesional | Crea y edita su perfil público (`/cuenta/perfil/`) | **C**rear / **U**pdate |
| Profesional | Agrega, ve, edita y elimina los servicios que ofrece (`/cuenta/servicios/`) | CRUD completo |
| Profesional | Acepta, rechaza o finaliza las solicitudes recibidas | **U**pdate |

El profesional **no** puede asignarse nivel, calificación ni reseñas: eso lo administra el
personal desde `/gestion/`.

## CRUD (panel de gestión)

En `/gestion/` (enlace "Gestión" del menú, visible solo para administradores) se puede
Crear, Leer, Actualizar y Eliminar cada tabla: categorías, servicios, profesionales, fichas
de servicio, registros y solicitudes. Solo entra un usuario administrador (`is_staff`): si no
hay sesión iniciada, redirige a `/gestion/ingresar/`, un login con el diseño de Skilly (no el de
`/admin/`). Todas las listas tienen búsqueda
(`?q=`) y paginación de 10 en 10.

| Operación | URL | Vista |
|-----------|-----|-------|
| Leer (lista) | `/gestion/<tabla>/` | `<modelo>_lista` |
| Crear | `/gestion/<tabla>/crear/` | `<modelo>_crear` |
| Actualizar | `/gestion/<tabla>/<id>/editar/` | `<modelo>_editar` |
| Eliminar | `/gestion/<tabla>/<id>/eliminar/` | `<modelo>_eliminar` |

- `marketplace/forms.py`: un `ModelForm` por modelo, con validaciones (calificación de 0 a 5
  también en el modelo, slug automático, correo único y contraseña con hash en `Registro`),
  más los formularios públicos (registro, ingreso, perfil, servicios y solicitudes).
- `marketplace/views_crud.py`: las vistas del panel. Crear y editar usan el mismo helper
  `_formulario()`. Eliminar pide confirmación y no deja borrar una ficha que tenga
  solicitudes (`on_delete=PROTECT`).
- `marketplace/templates/marketplace/crud/`: una lista por tabla, más un formulario y una
  confirmación de borrado que comparten todas las tablas.

Pruebas automáticas (CRUD del panel, registro e ingreso, y los flujos de cliente y
profesional; usan una base temporal `test_skilly`):

```bash
python manage.py test marketplace
```

## Requisitos de la Evaluación 3 (dónde está cada uno)

| Requisito de la pauta | Dónde está |
|-----------------------|------------|
| Conexión a MySQL, modelos relacionados y migraciones | `settings.py` (`DATABASES`), `models.py`, `migrations/`, `crear_base_datos.sql` |
| Django Admin (registro de modelos, búsquedas, filtros, listas) | `marketplace/admin.py` → entrar en `/admin/` con el superusuario |
| CRUD con formularios, validación y mensajes | `/gestion/` (`views_crud.py`) y `/cuenta/...` (`views_cuenta.py`) |
| Autenticación de Django (inicio y cierre de sesión, usuarios) | `accesos.py` usa `login()` y `logout()` de `django.contrib.auth`; cada cuenta pública tiene su `auth.User` (se ven en `/admin/` > Usuarios) |
| Control de acceso (usuario normal vs administrador) | `@registro_requerido(...)` para clientes y profesionales; `@staff_member_required` (`is_staff`) para `/gestion/` |
| Protección según permisos | Cada vista de `/gestion/` exige su permiso nativo (`@con_permiso('marketplace.add_categoria')`, etc.); los botones se ocultan con `{% if perms... %}`. Grupo **Moderadores** (migración `0004`): ve todo y modifica fichas y solicitudes, pero no crea ni elimina. Sin permiso: página 403 |
| Sesiones | `request.session` guarda al usuario y la respuesta del captcha; el menú y las vistas dependen de la sesión |
| Cookies | Aviso de cookies donde el usuario elige **necesarias** y **preferencias** (`cookies.py`, `views.py`, `/cookies/`). `consentimiento_cookies` guarda la elección y `nivel_preferido` recuerda el filtro de nivel solo si se aceptan las preferencias. Sin las necesarias no se puede registrar ni iniciar sesión |

Demostración sugerida: ingresar a `/admin/` (gestión de registros y usuarios) → CRUD de una solicitud
como cliente → cerrar sesión → intentar abrir `/gestion/` o `/cuenta/solicitudes/` sin sesión (te redirige al login)
→ aceptar cookies en el aviso, filtrar por nivel y revisar `nivel_preferido` en las herramientas del navegador.

Si ya tenías la base creada, `python manage.py migrate` aplica también las migraciones `0003`
(enlace cuenta pública ↔ usuario de Django) y `0004` (grupo Moderadores).

Para mostrar los privilegios diferenciados: en `/admin/` > Usuarios crea un usuario, marca
"Es staff" y agrégalo al grupo **Moderadores**; al entrar con él a `/gestion/` ve las tablas,
pero no los botones de crear ni eliminar, y si abre `/gestion/categorias/crear/` recibe un 403.

## Modelo de datos

```
Categoria 1──N Servicio 1──N FichaServicio N──1 Profesional
                                  │
                                  1
                                  │
                                  N
Registro (cliente) 1──N Solicitud ┘
Registro (profesional) 1──1 Profesional   (perfil público de la cuenta)
```

- `Categoria`: agrupa servicios (Electricidad & Plomería, etc.).
- `Servicio`: servicio concreto dentro de una categoría.
- `Profesional`: ficha de la persona (nivel, calificación, habilidades blandas, debilidades).
- `FichaServicio`: tabla intermedia. Un profesional ofreciendo un servicio, con precio y
  descripción propios. Un mismo servicio tiene varias fichas entre las que se puede elegir.
- `Registro`: la cuenta (Profesional / Cliente) con correo único y contraseña con hash.
  Si es profesional, `profesional` apunta a su perfil público.
- `Solicitud`: un cliente elige una ficha. El cliente la crea, el profesional la responde
  (pendiente → aceptada/rechazada → finalizada) y el personal puede administrarla en /gestion/.

## Estructura

```
skilly/
├── manage.py
├── requirements.txt
├── crear_base_datos.sql      # crea la base "skilly" y el usuario en MySQL
├── skilly_project/           # Configuración del proyecto
└── marketplace/               # App con toda la lógica
    ├── models.py               # Categoria, Servicio, Profesional, FichaServicio, Registro, Solicitud
    ├── views.py                 # inicio() (registro), lista_servicios(), profesionales_por_categoria(), detalle_servicio(), detalle_profesional()
    ├── views_cuenta.py          # ingreso/salida, solicitudes del cliente, perfil y servicios del profesional
    ├── views_crud.py            # CRUD de todas las tablas (/gestion/)
    ├── accesos.py               # sesión de las cuentas y decorador registro_requerido
    ├── context_processors.py    # deja la cuenta con sesión disponible en los templates
    ├── utilidades.py            # búsqueda y paginación de listas
    ├── forms.py                 # ModelForms del panel y formularios públicos
    ├── tests.py                 # pruebas automáticas
    ├── urls.py
    ├── admin.py
    ├── fixtures/datos_iniciales.json   # datos de ejemplo
    ├── templates/marketplace/   # base.html, inicio.html, lista_servicios.html, profesionales.html, servicio.html, detalle_profesional.html
    │   ├── cuenta/              # ingresar, solicitar, solicitudes, perfil, servicios
    │   └── crud/                # gestion.html, *_lista.html, formulario.html, confirmar_eliminar.html
    └── static/marketplace/css/  # estilos.css
```

## Qué explicar en la presentación

- **Models:** 6 modelos en `marketplace/models.py`. La relación muchos a muchos
  entre `Servicio` y `Profesional` se resuelve con `FichaServicio` (`through`),
  que guarda precio, descripción y disponibilidad de cada oferta.
- **Views:** `inicio()` usa `if` para decidir qué tipo de registro mostrar y un `ModelForm`
  (`RegistroPublicoForm`) para validar; `lista_servicios()` usa un `for` para calcular el
  conteo de profesionales por categoría; `profesionales_por_categoria()` usa `if` para
  aplicar el filtro de nivel; `detalle_servicio()` y `detalle_profesional()` muestran las
  fichas elegibles; `views_cuenta.py` contiene el CRUD que usan clientes y profesionales.
- **Templates:** `base.html` define navbar/footer comunes; las demás extienden
  con `{% extends %}` y muestran datos dinámicos con `{{ }}`, `{% for %}` y `{% if %}`.
- **Base de datos:** MySQL (base `skilly`), configurada en `DATABASES` de `settings.py`
  con el driver `mysqlclient`. Las tablas las crea `migrate` a partir de los modelos y
  coinciden con el diagrama. Se pueden revisar en HeidiSQL.
- **CRUD:** en `/gestion/`, cada tabla tiene listar, crear, editar y eliminar
  (`views_crud.py`), con `ModelForm` para validar (`forms.py`). Además, clientes y
  profesionales hacen su propio CRUD desde la interfaz pública (`views_cuenta.py`).
  Se demuestra con `python manage.py test marketplace`.
- **Seguridad:** contraseñas con hash y validadores, CSRF, correo único, sesión por cuenta
  y comprobación de dueño en cada vista (nadie edita datos ajenos).
- **ODS:** ODS 8 (Trabajo decente y crecimiento económico): Skilly formaliza y da
  visibilidad al trabajo independiente, con niveles de progresión
  (Emergente → Innovador) que incentivan la calidad.
