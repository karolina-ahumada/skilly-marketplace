import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    """
    - Profesional.calificacion: validadores 0-5 a nivel de modelo.
    - Registro.email: ahora es único (identifica la cuenta).
    - Registro.profesional: enlaza la cuenta con su perfil público.

    OJO: si ya hay registros con el mismo correo, hay que borrar o corregir
    los duplicados ANTES de migrar (el índice único fallaría).
    """

    dependencies = [
        ('marketplace', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='profesional',
            name='calificacion',
            field=models.DecimalField(
                decimal_places=1,
                default=5.0,
                max_digits=2,
                validators=[
                    django.core.validators.MinValueValidator(0),
                    django.core.validators.MaxValueValidator(5),
                ],
            ),
        ),
        migrations.AlterField(
            model_name='registro',
            name='email',
            field=models.EmailField(max_length=254, unique=True),
        ),
        migrations.AddField(
            model_name='registro',
            name='profesional',
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='cuenta',
                to='marketplace.profesional',
            ),
        ),
    ]
