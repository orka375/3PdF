from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("kartenserver", "0002_person")]
    operations = [
        migrations.AddField(
            model_name="person", name="assignment",
            field=models.CharField(max_length=120, blank=True),
        ),
    ]
