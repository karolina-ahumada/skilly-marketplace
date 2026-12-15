from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password, check_password
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class Categoria(models.Model):
    """Agrupa servicios (antes era la lista CATEGORIAS con choices)."""

    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=40, unique=True)
    icono = models.CharField(max_length=10, blank=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Servicio(models.Model):
    """Un servicio concreto, ej: 'Instalación eléctrica' dentro de Electricidad & Plomería."""

    categoria = models.ForeignKey(
        Categoria, on_delete=models.CASCADE, related_name='servicios'
    )
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)

    class Meta:
        ordering = ['categoria', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['categoria', 'nombre'], name='servicio_unico_por_categoria'
            )
        ]

    def __str__(self):
        return f"{self.nombre} ({self.categoria})"


class Profesional(models.Model):
    """Ficha base de la persona. Lo que ofrece va en FichaServicio."""

    NIVELES = [
        ('emergente', 'Talento Emergente'),
        ('capacitado', 'Profesional Capacitado'),
        ('avanzado', 'Especialista Avanzado'),
        ('innovador', 'Innovador Creativo'),
    ]

    nombre = models.CharField(max_length=100)
    especialidad = models.CharField(max_length=100)
    ciudad = models.CharField(max_length=60)
    nivel = models.CharField(max_length=20, choices=NIVELES, default='emergente')
    # Los validadores viven en el modelo (no solo en el formulario): así la regla
    # 0-5 también se cumple desde /admin/, desde un shell o desde cualquier otro form.
    calificacion = models.DecimalField(
        max_digits=2, decimal_places=1, default=5.0,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    numero_resenas = models.PositiveIntegerField(default=0)
    tags = models.CharField(
        max_length=150,
        help_text='Separadas por coma, ej: Instalaciones, Urgencias'
    )
    habilidades_blandas = models.TextField(blank=True)
    debilidades = models.TextField(blank=True)

    # Relación muchos a muchos: un profesional ofrece varios servicios y un
    # servicio lo ofrecen varios profesionales. 'through' agrega datos propios.
    servicios = models.ManyToManyField(
        Servicio, through='FichaServicio', related_name='profesionales'
    )

    class Meta:
        ordering = ['-calificacion']

    def __str__(self):
        return f"{self.nombre} ({self.especialidad})"

    def lista_tags(self):
        """Devuelve los tags como lista, para recorrerlos con {% for %}."""
        return [t.strip() for t in self.tags.split(',') if t.strip()]


class FichaServicio(models.Model):
    """
    Opción elegible: un profesional ofreciendo un servicio.
    Para un mismo Servicio hay varias fichas (una por profesional),
    cada una con su propio precio y descripción.
    """

    servicio = models.ForeignKey(
        Servicio, on_delete=models.CASCADE, related_name='fichas'
    )
    profesional = models.ForeignKey(
        Profesional, on_delete=models.CASCADE, related_name='fichas'
    )
    precio_referencial = models.PositiveIntegerField(
        null=True, blank=True, help_text='Precio desde, en pesos'
    )
    descripcion = models.TextField(
        blank=True, help_text='Cómo ofrece este profesional este servicio'
    )
    disponible = models.BooleanField(default=True)

    class Meta:
        ordering = ['-profesional__calificacion']
        verbose_name = 'ficha de servicio'
        verbose_name_plural = 'fichas de servicio'
        constraints = [
            models.UniqueConstraint(
                fields=['servicio', 'profesional'], name='ficha_unica_por_servicio'
            )
        ]

    def __str__(self):
        return f"{self.profesional.nombre} - {self.servicio.nombre}"


class Registro(models.Model):
    """
    Cuenta de usuario con onboarding dual: una persona se inscribe como
    Profesional (ofrece un servicio) o como Cliente (busca uno) e ingresa
    con su correo y contraseña.
    """

    TIPOS_USUARIO = [
        ('profesional', 'Soy Profesional'),
        ('cliente', 'Soy Cliente'),
    ]

    tipo_usuario = models.CharField(max_length=15, choices=TIPOS_USUARIO)
    nombre = models.CharField(max_length=60)
    apellido = models.CharField(max_length=60, blank=True)
    # unique=True: el correo identifica la cuenta y se usa para ingresar.
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    ciudad = models.CharField(max_length=60, blank=True)
    organizacion = models.CharField(max_length=100, blank=True)
    servicio_solicitado = models.TextField(blank=True)
    # Si la cuenta es de un profesional, aquí queda enlazado su perfil público
    # (el que aparece en el marketplace). Se crea desde "Mi perfil".
    profesional = models.OneToOneField(
        Profesional,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='cuenta',
    )
    # Usuario nativo de Django (auth.User) de esta cuenta: se crea al primer ingreso
    # y permite usar login()/logout() de django.contrib.auth. Se ve en /admin/ > Usuarios.
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.SET_NULL,
        related_name='cuenta_skilly',
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    def set_password(self, raw_password):
        """Guarda la contraseña encriptada (hash), nunca en texto plano."""
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        """Compara una contraseña escrita con el hash guardado."""
        if not self.password:
            return False
        return check_password(raw_password, self.password)

    def __str__(self):
        return f"{self.nombre} - {self.get_tipo_usuario_display()}"


class Solicitud(models.Model):
    """Un cliente elige una ficha (profesional + servicio) y la solicita."""

    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('aceptada', 'Aceptada'),
        ('rechazada', 'Rechazada'),
        ('finalizada', 'Finalizada'),
    ]

    cliente = models.ForeignKey(
        Registro,
        on_delete=models.CASCADE,
        related_name='solicitudes',
        limit_choices_to={'tipo_usuario': 'cliente'},
    )
    ficha = models.ForeignKey(
        FichaServicio, on_delete=models.PROTECT, related_name='solicitudes'
    )
    estado = models.CharField(max_length=15, choices=ESTADOS, default='pendiente')
    mensaje = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado_en']

    def __str__(self):
        return f"{self.cliente.nombre} -> {self.ficha} ({self.get_estado_display()})"


@receiver(post_delete, sender=Registro)
def borrar_usuario_nativo(sender, instance, **kwargs):
    """Al borrar una cuenta pública también se borra su usuario de Django (nunca el personal)."""
    if instance.usuario_id:
        get_user_model().objects.filter(pk=instance.usuario_id, is_staff=False).delete()
