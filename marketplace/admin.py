from django.contrib import admin
from .models import Categoria, Servicio, Profesional, FichaServicio, Registro, Solicitud


class FichaServicioInline(admin.TabularInline):
    model = FichaServicio
    extra = 1


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'slug', 'icono')
    search_fields = ('nombre', 'slug')
    prepopulated_fields = {'slug': ('nombre',)}


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria')
    list_filter = ('categoria',)
    search_fields = ('nombre', 'descripcion', 'categoria__nombre')
    inlines = [FichaServicioInline]


@admin.register(Profesional)
class ProfesionalAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'especialidad', 'nivel', 'ciudad', 'calificacion', 'numero_resenas')
    list_filter = ('nivel', 'ciudad')
    search_fields = ('nombre', 'especialidad', 'ciudad', 'tags')
    inlines = [FichaServicioInline]


@admin.register(FichaServicio)
class FichaServicioAdmin(admin.ModelAdmin):
    list_display = ('profesional', 'servicio', 'precio_referencial', 'disponible')
    list_filter = ('disponible', 'servicio__categoria')
    search_fields = ('profesional__nombre', 'servicio__nombre', 'descripcion')


@admin.register(Registro)
class RegistroAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'tipo_usuario', 'email', 'ciudad', 'organizacion', 'creado_en')
    list_filter = ('tipo_usuario', 'ciudad')
    search_fields = ('nombre', 'apellido', 'email', 'ciudad', 'organizacion')
    # El hash no se edita a mano; la contraseña se cambia desde /gestion/.
    readonly_fields = ('password',)


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ('cliente', 'ficha', 'estado', 'creado_en')
    list_filter = ('estado', 'creado_en')
    search_fields = (
        'cliente__nombre', 'cliente__email',
        'ficha__profesional__nombre', 'ficha__servicio__nombre',
    )


# Títulos del panel /admin/ (en vez de "Administración de Django").
admin.site.site_header = 'Administración de Skilly'
admin.site.site_title = 'Skilly'
admin.site.index_title = 'Gestión de datos y usuarios'
