import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [migrations.CreateModel(
        name="Karteneintrag",
        fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("title", models.CharField(max_length=100)),
            ("layer", models.CharField(db_index=True, max_length=24)),
            ("kind", models.CharField(max_length=12)),
            ("feature", models.JSONField()),
        ],
        options={"ordering": ["layer", "title", "id"]},
    )]
