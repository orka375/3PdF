import uuid
from django.db import models


class Karteneintrag(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100)
    layer = models.CharField(max_length=24, db_index=True)
    kind = models.CharField(max_length=12)
    feature = models.JSONField()

    class Meta:
        ordering = ["layer", "title", "id"]
