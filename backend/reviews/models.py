import uuid

from django.conf import settings
from django.db import models


class Workspace(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_workspace_name")]


class Document(models.Model):
    workspace = models.ForeignKey(Workspace, null=True, on_delete=models.PROTECT)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    request_id = models.UUIDField()
    title = models.CharField(max_length=240)
    active_number = models.PositiveIntegerField(default=1)
    counter = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "request_id"], name="unique_import"),
        ]


class Snapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, related_name="versions", on_delete=models.CASCADE)
    source = models.TextField()
    images = models.JSONField(default=dict)
    number = models.PositiveIntegerField(default=1)
    request_id = models.UUIDField(null=True)
    title = models.CharField(max_length=240, default="")
    position = models.JSONField(default=dict)
    draft = models.JSONField(default=dict)
    draft_token = models.PositiveIntegerField(default=0)
    complete = models.BooleanField(default=False)
    comparison = models.JSONField(default=dict)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["document", "number"], name="unique_version"),
            models.UniqueConstraint(fields=["document", "request_id"], name="unique_revision_request"),
        ]

    parser_version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)


class Section(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(Snapshot, related_name="sections", on_delete=models.CASCADE)
    reviewed = models.BooleanField(default=False)
    ordinal = models.PositiveIntegerField()
    label = models.TextField()
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()

    class Meta:
        ordering = ["ordinal"]
        constraints = [
            models.UniqueConstraint(fields=["snapshot", "ordinal"], name="unique_ordinal"),
            models.CheckConstraint(condition=models.Q(end__gt=models.F("start")), name="positive_range"),
        ]


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(Snapshot, related_name="comments", on_delete=models.CASCADE)
    section = models.ForeignKey(Section, related_name="comments", on_delete=models.CASCADE, null=True)
    origin = models.ForeignKey(Section, related_name="+", on_delete=models.CASCADE)
    kind = models.CharField(max_length=8, default="request")
    resolved = models.BooleanField(default=False)
    line = models.PositiveIntegerField(null=True)
    placed_line = models.PositiveIntegerField(null=True)
    removed_from = models.ForeignKey(Section, related_name="+", on_delete=models.CASCADE, null=True)
    quote = models.TextField(default="")
    request_id = models.UUIDField()
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["section", "request_id"], name="unique_section_comment"),
        ]


class ReviewItem(models.Model):
    """A missing section or (when old_section is null) a title change."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(Snapshot, related_name="review_items", on_delete=models.CASCADE)
    previous = models.ForeignKey(Snapshot, related_name="+", on_delete=models.CASCADE)
    old_section = models.ForeignKey(Section, null=True, on_delete=models.CASCADE)
    acknowledged = models.BooleanField(default=False)

    class Meta:
        ordering = ["previous__number", "old_section__ordinal"]
