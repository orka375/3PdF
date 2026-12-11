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
    unit = models.CharField(max_length=24, db_index=True)
    home_unit = models.CharField(max_length=24, blank=True)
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


class StatusSection(models.Model):
    unit = models.CharField(max_length=24)
    chapter = models.CharField(max_length=24)
    values = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["unit", "chapter"]
        constraints = [
            models.UniqueConstraint(fields=["unit", "chapter"], name="unique_unit_status_chapter"),
        ]


class Detachment(models.Model):
    name = models.CharField(max_length=16, unique=True)
    affiliation = models.CharField(max_length=8, default='friend')
    visible_kp = models.BooleanField(default=True)
    visible_admin = models.BooleanField(default=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='detachment')
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['name']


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


class SharedFolder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='folders')
    name = models.CharField(max_length=160)
    name_key = models.CharField(max_length=480)
    system_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ['name_key', 'id']
        constraints = [
            models.UniqueConstraint(fields=['parent', 'name_key'], name='share_folder_unique_child'),
            models.UniqueConstraint(fields=['name_key'], condition=models.Q(parent__isnull=True),
                                    name='share_folder_unique_root'),
        ]


class SharedFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    folder = models.ForeignKey(SharedFolder, null=True, blank=True, on_delete=models.PROTECT, related_name='files')
    rapport_point = models.ForeignKey('RapportPoint', null=True, blank=True, on_delete=models.SET_NULL, related_name='files')
    name = models.CharField(max_length=200)
    storage_key = models.CharField(max_length=100, unique=True)
    size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ['name', '-created_at', 'id']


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


class Rapport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=160)
    date = models.DateField(db_index=True)
    template = models.CharField(max_length=24)
    structure = models.JSONField(default=dict)
    files_folder = models.ForeignKey(SharedFolder, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ['-date', '-created_at', '-id']


class RapportPoint(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rapport = models.ForeignKey(Rapport, on_delete=models.CASCADE, related_name='points')
    owner = models.CharField(max_length=24)
    section = models.CharField(max_length=12)
    topic = models.CharField(max_length=24)
    text = models.CharField(max_length=160)
    version = models.PositiveIntegerField(default=1)
    todo = models.OneToOneField(PlanningItem, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name='rapport_point')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ['created_at', 'id']
