import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_env(ruta):
    """Lee un archivo .env sencillo (CLAVE=valor) sin dependencias externas.

    Las variables de entorno reales tienen prioridad sobre el archivo.
    """
    if not ruta.is_file():
        return
    # utf-8-sig: en Windows muchos editores guardan el archivo con BOM; así no molesta.
    for linea in ruta.read_text(encoding='utf-8-sig').splitlines():
        linea = linea.strip()
        if not linea or linea.startswith('#') or '=' not in linea:
            continue
        clave, _, valor = linea.partition('=')
        os.environ.setdefault(clave.strip(), valor.strip().strip('"\''))


_cargar_env(BASE_DIR / '.env')

# --- Seguridad ---
# En producción estos valores se definen con variables de entorno:
#   DJANGO_SECRET_KEY, DJANGO_DEBUG=False, DJANGO_ALLOWED_HOSTS=midominio.cl,www.midominio.cl
# La clave por defecto sirve SOLO para desarrollo local.
CLAVE_DE_DESARROLLO = 'clave-secreta-solo-para-desarrollo-academico-cambiar-en-produccion'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', CLAVE_DE_DESARROLLO)

DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'si', 'sí')

ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h.strip()]

if not DEBUG:
    if SECRET_KEY == CLAVE_DE_DESARROLLO:
        raise ImproperlyConfigured('Con DEBUG desactivado debes definir DJANGO_SECRET_KEY.')
    # Las cookies de sesión y CSRF solo viajan por HTTPS.
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'marketplace',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'skilly_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'marketplace.context_processors.cuenta',
                'marketplace.context_processors.aviso_cookies',
            ],
        },
    },
]

WSGI_APPLICATION = 'skilly_project.wsgi.application'

# Base de datos MySQL. Antes de migrar, crea la base y el usuario con
# crear_base_datos.sql. Los valores se leen de variables de entorno o del
# archivo .env (copia .env.example a .env). La contraseña NO tiene valor por
# defecto: debes definir MYSQL_PASSWORD.
if not os.environ.get('MYSQL_PASSWORD'):
    raise ImproperlyConfigured(
        'Define la variable de entorno MYSQL_PASSWORD (o copia .env.example a .env). Ver README.'
    )

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.environ.get('MYSQL_DATABASE', 'skilly'),
        'USER': os.environ.get('MYSQL_USER', 'skilly_user'),
        'PASSWORD': os.environ['MYSQL_PASSWORD'],
        'HOST': os.environ.get('MYSQL_HOST', 'localhost'),
        'PORT': os.environ.get('MYSQL_PORT', '3306'),
        'OPTIONS': {
            # utf8mb4 para guardar emojis (los íconos de las categorías).
            'charset': 'utf8mb4',
        },
        'TEST': {
            'NAME': 'test_skilly',
            'CHARSET': 'utf8mb4',
            'COLLATION': 'utf8mb4_unicode_ci',
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
