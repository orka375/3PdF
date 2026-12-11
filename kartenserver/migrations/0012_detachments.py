from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def home_units(apps, schema_editor):
    Person = apps.get_model('kartenserver', 'Person')
    Person.objects.update(home_unit=models.F('unit'))


class Migration(migrations.Migration):
    dependencies = [
        ('kartenserver', '0011_rapport_files_folder_sharedfile_rapport_point_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.RemoveConstraint(model_name='person', name='person_valid_unit'),
        migrations.RemoveConstraint(model_name='statussection', name='status_valid_unit'),
        migrations.AlterField(model_name='person', name='unit', field=models.CharField(db_index=True, max_length=24)),
        migrations.AlterField(model_name='statussection', name='unit', field=models.CharField(max_length=24)),
        migrations.AddField(model_name='person', name='home_unit', field=models.CharField(blank=True, max_length=24)),
        migrations.RunPython(home_units, migrations.RunPython.noop),
        migrations.CreateModel(name='Detachment', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('name', models.CharField(max_length=16, unique=True)),
            ('affiliation', models.CharField(default='friend', max_length=8)),
            ('visible_kp', models.BooleanField(default=True)),
            ('visible_admin', models.BooleanField(default=True)),
            ('version', models.PositiveIntegerField(default=1)),
            ('user', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='detachment', to=settings.AUTH_USER_MODEL)),
        ], options={'ordering': ['name']}),
    ]
