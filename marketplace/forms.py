import secrets

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.utils.text import slugify

from .models import Categoria, Servicio, Profesional, FichaServicio, Registro, Solicitud


# ===========================================================================
# Formularios del panel de gestión (/gestion/, solo personal administrativo)
# ===========================================================================

class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ['nombre', 'slug', 'icono']
        labels = {'slug': 'Slug (para la URL)', 'icono': 'Ícono (emoji)'}
        help_texts = {'slug': 'Si lo dejas vacío se genera a partir del nombre.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False

    def clean_slug(self):
        """Si no escriben un slug, lo armamos desde el nombre."""
        slug = self.cleaned_data.get('slug')
        if not slug:
            slug = slugify(self.cleaned_data.get('nombre', ''))
        return slug


class ServicioForm(forms.ModelForm):
    class Meta:
        model = Servicio
        fields = ['categoria', 'nombre', 'descripcion']
        labels = {'categoria': 'Categoría', 'descripcion': 'Descripción'}


class ProfesionalForm(forms.ModelForm):
    class Meta:
        model = Profesional
        # 'servicios' no va aquí: se asignan creando fichas de servicio.
        fields = [
            'nombre', 'especialidad', 'ciudad', 'nivel', 'calificacion',
            'numero_resenas', 'tags', 'habilidades_blandas', 'debilidades',
        ]
        labels = {
            'calificacion': 'Calificación (0 a 5)',
            'numero_resenas': 'Número de reseñas',
            'habilidades_blandas': 'Habilidades blandas',
        }

    # El rango 0-5 ya lo exigen los validadores del modelo; este método solo
    # deja un mensaje más claro para quien edita desde el panel.
    def clean_calificacion(self):
        calificacion = self.cleaned_data['calificacion']
        if calificacion < 0 or calificacion > 5:
            raise forms.ValidationError('La calificación debe estar entre 0 y 5.')
        return calificacion


class FichaServicioForm(forms.ModelForm):
    class Meta:
        model = FichaServicio
        fields = ['servicio', 'profesional', 'precio_referencial', 'descripcion', 'disponible']
        labels = {'precio_referencial': 'Precio referencial', 'descripcion': 'Descripción'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El nombre de cada servicio incluye su categoría: la traemos junta.
        self.fields['servicio'].queryset = Servicio.objects.select_related('categoria')


class RegistroForm(forms.ModelForm):
    # Campo aparte: la contraseña nunca se muestra, solo se reemplaza.
    nueva_password = forms.CharField(
        label='Contraseña',
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    class Meta:
        model = Registro
        fields = [
            'tipo_usuario', 'nombre', 'apellido', 'email', 'telefono',
            'ciudad', 'organizacion', 'servicio_solicitado', 'profesional',
        ]
        labels = {
            'tipo_usuario': 'Tipo de usuario',
            'telefono': 'Teléfono',
            'organizacion': 'Organización',
            'servicio_solicitado': 'Servicio solicitado',
            'profesional': 'Perfil profesional enlazado',
        }
        error_messages = {
            'email': {'unique': 'Ya existe una cuenta con este correo.'},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Al crear es obligatoria; al editar, vacía significa "no cambiarla".
        if self.instance.pk:
            self.fields['nueva_password'].help_text = 'Déjala vacía para mantener la actual.'
        else:
            self.fields['nueva_password'].required = True

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()

    def clean_nueva_password(self):
        clave = self.cleaned_data['nueva_password']
        if clave:
            # Usa los AUTH_PASSWORD_VALIDATORS de settings.py (largo, claves comunes...).
            validate_password(clave)
        return clave

    def save(self, commit=True):
        registro = super().save(commit=False)
        if self.cleaned_data['nueva_password']:
            registro.set_password(self.cleaned_data['nueva_password'])
        if commit:
            registro.save()
        return registro


class SolicitudForm(forms.ModelForm):
    class Meta:
        model = Solicitud
        fields = ['cliente', 'ficha', 'estado', 'mensaje']
        labels = {'ficha': 'Ficha (profesional - servicio)'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Trae profesional y servicio en la misma consulta para armar las opciones.
        self.fields['ficha'].queryset = FichaServicio.objects.select_related(
            'profesional', 'servicio'
        )


# ===========================================================================
# Formularios públicos (cuentas de clientes y profesionales)
# ===========================================================================

class RegistroPublicoForm(forms.ModelForm):
    """
    Registro de una cuenta nueva. Según el tipo ('profesional' o 'cliente')
    muestra campos distintos, igual que el toggle de la pantalla de inicio.
    El tipo NO es un campo del formulario: lo decide la vista y se fija al guardar.
    """

    clave = forms.CharField(
        label='Contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Crea una contraseña',
            'autocomplete': 'new-password',
        }),
        help_text='Mínimo 8 caracteres. Evita claves comunes o solo números.',
    )

    class Meta:
        model = Registro
        fields = [
            'nombre', 'apellido', 'email', 'telefono', 'ciudad',
            'organizacion', 'servicio_solicitado',
        ]
        labels = {
            'telefono': 'Teléfono',
            'email': 'Correo electrónico',
            'organizacion': 'Organización',
            'servicio_solicitado': '¿Qué servicio necesitas?',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Tu nombre'}),
            'apellido': forms.TextInput(attrs={'placeholder': 'Tu apellido'}),
            'email': forms.EmailInput(attrs={'placeholder': 'tu@correo.com', 'autocomplete': 'email'}),
            'telefono': forms.TextInput(attrs={'placeholder': '+56 9 0000 0000'}),
            'ciudad': forms.TextInput(attrs={'placeholder': '¿En qué ciudad?'}),
            'servicio_solicitado': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Describe lo que necesitas y cuándo lo necesitas...',
            }),
        }
        error_messages = {
            'email': {'unique': 'Ya existe una cuenta con este correo. Puedes ingresar con ella.'},
        }

    def __init__(self, *args, tipo='profesional', **kwargs):
        super().__init__(*args, **kwargs)
        self.tipo = tipo

        # --- Condicional (if): cada tipo de usuario ve sus propios campos ---
        if tipo == 'profesional':
            del self.fields['servicio_solicitado']
            self.fields['apellido'].required = True
            self.fields['organizacion'].widget.attrs['placeholder'] = 'Empresa, institución o independiente'
        else:
            del self.fields['apellido']
            self.fields['organizacion'].widget.attrs['placeholder'] = 'Empresa, colegio o familia'

        self.order_fields([
            'nombre', 'apellido', 'email', 'clave', 'telefono',
            'ciudad', 'organizacion', 'servicio_solicitado',
        ])

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()

    def clean_clave(self):
        clave = self.cleaned_data['clave']
        validate_password(clave)
        return clave

    def save(self, commit=True):
        registro = super().save(commit=False)
        registro.tipo_usuario = self.tipo
        registro.set_password(self.cleaned_data['clave'])
        if commit:
            registro.save()
        return registro


# ---------------------------------------------------------------------------
# Captcha del inicio de sesión
# ---------------------------------------------------------------------------

CLAVE_CAPTCHA = 'captcha_respuesta'


class CampoCaptcha(forms.NumberInput):
    """No repite la respuesta anterior: cada intento trae una pregunta nueva."""

    def format_value(self, value):
        return None


class CaptchaMixin:
    """
    Agrega una suma simple que solo una persona responde. La respuesta correcta
    se guarda en la sesión (en el servidor), así el navegador nunca la ve.
    """

    def agregar_captcha(self, request):
        # Primero leemos la respuesta de la pregunta que la persona tenía en pantalla
        # y después generamos la pregunta nueva para el próximo intento.
        self.respuesta_captcha = request.session.get(CLAVE_CAPTCHA)
        a, b = secrets.randbelow(9) + 1, secrets.randbelow(9) + 1
        request.session[CLAVE_CAPTCHA] = a + b
        self.fields['captcha'] = forms.IntegerField(
            label=f'Verificación: ¿cuánto es {a} + {b}?',
            widget=CampoCaptcha(attrs={'autocomplete': 'off', 'inputmode': 'numeric'}),
        )

    def clean_captcha(self):
        respuesta = self.cleaned_data['captcha']
        if self.respuesta_captcha is None or respuesta != self.respuesta_captcha:
            raise forms.ValidationError('La respuesta de verificación no es correcta. Inténtalo de nuevo.')
        return respuesta


class IngresarForm(CaptchaMixin, forms.Form):
    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        self.agregar_captcha(request)

    email = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={'placeholder': 'tu@correo.com', 'autocomplete': 'email'}),
    )
    clave = forms.CharField(
        label='Contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )


class IngresarPersonalForm(CaptchaMixin, AdminAuthenticationForm):
    """Login del panel /gestion/: el de /admin/ (solo is_staff) más el captcha."""

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.agregar_captcha(request)

    def clean(self):
        # Si el captcha está mal ni siquiera se revisa la contraseña.
        if self.has_error('captcha'):
            return self.cleaned_data
        return super().clean()


class PerfilProfesionalForm(forms.ModelForm):
    """
    Lo que un profesional puede editar de su propio perfil. Nivel, calificación
    y reseñas NO están aquí: no deben poder auto-asignárselos.
    """

    class Meta:
        model = Profesional
        fields = ['nombre', 'especialidad', 'ciudad', 'tags', 'habilidades_blandas', 'debilidades']
        labels = {
            'nombre': 'Nombre público',
            'tags': 'Etiquetas',
            'habilidades_blandas': 'Habilidades blandas',
            'debilidades': 'Aspectos a mejorar',
        }
        widgets = {
            'habilidades_blandas': forms.Textarea(attrs={'rows': 3}),
            'debilidades': forms.Textarea(attrs={'rows': 3}),
        }


class FichaPropiaForm(forms.ModelForm):
    """Un profesional agrega o edita un servicio de SU perfil (el profesional lo fija la vista)."""

    class Meta:
        model = FichaServicio
        fields = ['servicio', 'precio_referencial', 'descripcion', 'disponible']
        labels = {
            'precio_referencial': 'Precio desde (en pesos)',
            'descripcion': 'Cómo ofreces este servicio',
            'disponible': 'Disponible para recibir solicitudes',
        }
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, profesional=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.profesional = profesional
        if profesional is not None:
            self.instance.profesional = profesional
        self.fields['servicio'].queryset = Servicio.objects.select_related('categoria')

    def clean(self):
        datos = super().clean()
        servicio = datos.get('servicio')
        # 'profesional' no es un campo del formulario, así que Django no revisa
        # la restricción (servicio, profesional) por su cuenta: la revisamos aquí.
        if servicio and self.profesional is not None:
            repetidas = FichaServicio.objects.filter(servicio=servicio, profesional=self.profesional)
            if self.instance.pk:
                repetidas = repetidas.exclude(pk=self.instance.pk)
            if repetidas.exists():
                self.add_error('servicio', 'Ya ofreces este servicio. Edita la ficha que ya tienes.')
        return datos


class SolicitudClienteForm(forms.ModelForm):
    """El cliente solo escribe el mensaje; cliente, ficha y estado los fija la vista."""

    class Meta:
        model = Solicitud
        fields = ['mensaje']
        labels = {'mensaje': 'Mensaje para el profesional'}
        widgets = {
            'mensaje': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Cuéntale qué necesitas, para cuándo y cualquier detalle útil...',
            }),
        }
