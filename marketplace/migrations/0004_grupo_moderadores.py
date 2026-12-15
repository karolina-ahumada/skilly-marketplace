from django.contrib.auth.management import create_permissions
from django.db import migrations

# El grupo "Moderadores" puede VER todas las tablas del panel y MODIFICAR fichas y
# solicitudes, pero no crear ni eliminar nada. El superusuario tiene todos los permisos.
PERMISOS_MODERADORES = [
    'view_categoria', 'view_servicio', 'view_profesional', 'view_fichaservicio',
    'view_registro', 'view_solicitud',
    'change_fichaservicio', 'change_solicitud',
]


def crear_grupo(apps, schema_editor):
    # Django crea los permisos al final de "migrate"; aquí los creamos antes
    # para poder asignarlos al grupo en una base de datos nueva.
    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    grupo, _ = Group.objects.get_or_create(name='Moderadores')
    grupo.permissions.set(Permission.objects.filter(
        content_type__app_label='marketplace', codename__in=PERMISOS_MODERADORES,
    ))


def borrar_grupo(apps, schema_editor):
    apps.get_model('auth', 'Group').objects.filter(name='Moderadores').delete()


class Migration(migrations.Migration):
    """Crea el grupo "Moderadores" con permisos limitados (privilegios diferenciados)."""

    dependencies = [
        ('marketplace', '0003_registro_usuario'),
        ('auth', '__latest__'),
        ('contenttypes', '__latest__'),
    ]

    operations = [
        migrations.RunPython(crear_grupo, borrar_grupo),
    ]
