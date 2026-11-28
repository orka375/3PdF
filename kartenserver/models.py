import uuid
from django.conf import settings
from django.db import models
from .permissions import UNITS


class Karteneintrag(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100)
    layer = models.CharField(max_length=24, db_index=True)
    kind = models.CharField(max_length=12)
    feature = models.JSONField()

    class Meta:
        ordering = ["layer", "title", "id"]


class Person(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    unit = models.CharField(max_length=24, choices=[(unit, unit) for unit in UNITS], db_index=True)
    rank = models.CharField(max_length=40, blank=True)
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=120, blank=True)
    assignment = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=120, blank=True)
    exercise_location = models.CharField(max_length=120, blank=True)
    comment = models.TextField(max_length=2000, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, related_name="people_created")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, related_name="people_updated")

    class Meta:
        ordering = ["unit", "name", "id"]
        constraints = [models.CheckConstraint(condition=models.Q(unit__in=UNITS), name="person_valid_unit")]


class StatusSection(models.Model):
    unit = models.CharField(max_length=24, choices=[(unit, unit) for unit in UNITS])
    chapter = models.CharField(max_length=24)
    values = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["unit", "chapter"]
        constraints = [
            models.UniqueConstraint(fields=["unit", "chapter"], name="unique_unit_status_chapter"),
            models.CheckConstraint(condition=models.Q(unit__in=UNITS), name="status_valid_unit"),
        ]


class SharedConfiguration(models.Model):
    key = models.CharField(max_length=24, unique=True)
    values = models.JSONField()
    version = models.PositiveIntegerField(default=1)


class FeatureRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=1000)
    author = models.CharField(max_length=120)
    state = models.CharField(max_length=24, default="Offen")
    created_at = models.DateTimeField(auto_now_add=True)


class FeatureVote(models.Model):
    request = models.ForeignKey(FeatureRequest, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["request", "user"], name="unique_feature_user_vote")]


class PlanningAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    contents = models.BinaryField()


class PlanningItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=8, choices=[('todo', 'To-do'), ('entry', 'Matrix entry')])
    payload = models.JSONField()
    creator = models.CharField(max_length=24)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='planning_created')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='planning_updated')
    attachments = models.ManyToManyField(PlanningAttachment, related_name='items')

    class Meta:
        ordering = ['created_at', 'id']


class MatrixLayout(models.Model):
    unit = models.CharField(max_length=24)
    category = models.CharField(max_length=24)
    payload = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['category', 'unit']
        constraints = [models.UniqueConstraint(fields=['unit', 'category'], name='unique_matrix_layout')]
