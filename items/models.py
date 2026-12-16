import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .storage import private_storage
from .validators import validate_image_file


def item_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    return f"item_images/{instance.kind}/{uuid.uuid4().hex}.{ext}"  # random name: never trust the uploaded one


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    icon = models.CharField(max_length=40, default="bi-box-seam", help_text="Bootstrap Icons class, e.g. bi-phone")
    is_sensitive = models.BooleanField(
        default=False,
        help_text="Photos of items in this category (ID cards, documents...) are hidden from the public.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class CampusLocation(models.Model):
    name = models.CharField(max_length=100, unique=True)
    area = models.CharField(max_length=60, blank=True, help_text="Zone / block, used for partial location matches")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ItemStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    CLAIMED = "claimed", "Claim approved"
    RETURNED = "returned", "Returned"


class ApprovalStatus(models.TextChoices):
    PENDING = "pending", "Awaiting approval"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class ReportBase(models.Model):
    """Fields shared by lost and found reports."""

    kind = ""  # "lost" or "found"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="%(class)ss")
    title = models.CharField("Item name", max_length=120)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="%(class)ss")
    location = models.ForeignKey(CampusLocation, on_delete=models.PROTECT, related_name="%(class)ss")
    description = models.TextField(help_text="Colour, brand, size, condition... Do not write personal numbers.")
    identifying_details = models.TextField(
        "Additional identifying details (private)",
        blank=True,
        help_text="Marks, serial numbers, contents. Only you and administrators can see this.",
    )
    image = models.ImageField(
        upload_to=item_image_path, storage=private_storage, blank=True, validators=[validate_image_file]
    )
    approval_status = models.CharField(max_length=10, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    status = models.CharField(max_length=10, choices=ItemStatus.choices, default=ItemStatus.ACTIVE)
    admin_note = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def event_date(self):
        raise NotImplementedError

    @property
    def is_public(self):
        return self.approval_status == ApprovalStatus.APPROVED

    def clean(self):
        if self.event_date and self.event_date > timezone.localdate():
            raise ValidationError({self.date_field: "The date cannot be in the future."})

    def get_absolute_url(self):
        return reverse("items:detail", args=[self.kind, self.pk])


class LostItem(ReportBase):
    kind = "lost"
    date_field = "lost_date"
    lost_date = models.DateField()

    class Meta(ReportBase.Meta):
        indexes = [
            models.Index(fields=["title"], name="lost_title_idx"),
            models.Index(fields=["approval_status", "status"], name="lost_state_idx"),
            models.Index(fields=["lost_date"], name="lost_date_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "title", "category", "lost_date"], name="uniq_lost_report_per_day"
            )
        ]

    @property
    def event_date(self):
        return self.lost_date


class FoundItem(ReportBase):
    kind = "found"
    date_field = "found_date"
    found_date = models.DateField()
    currently_kept_at = models.CharField(
        max_length=120, blank=True, help_text="Where the item is now, e.g. 'With me' or 'Security office'"
    )

    class Meta(ReportBase.Meta):
        indexes = [
            models.Index(fields=["title"], name="found_title_idx"),
            models.Index(fields=["approval_status", "status"], name="found_state_idx"),
            models.Index(fields=["found_date"], name="found_date_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "title", "category", "found_date"], name="uniq_found_report_per_day"
            )
        ]

    @property
    def event_date(self):
        return self.found_date


class ItemMatch(models.Model):
    """A suggested pairing between a lost and a found report. A suggestion is NOT proof of ownership."""

    lost_item = models.ForeignKey(LostItem, on_delete=models.CASCADE, related_name="matches")
    found_item = models.ForeignKey(FoundItem, on_delete=models.CASCADE, related_name="matches")
    score = models.PositiveSmallIntegerField()
    reasons = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-score"]
        constraints = [models.UniqueConstraint(fields=["lost_item", "found_item"], name="uniq_match_pair")]
        indexes = [models.Index(fields=["score"], name="match_score_idx")]

    def __str__(self):
        return f"{self.lost_item} ~ {self.found_item} ({self.score}%)"


class StatusHistory(models.Model):
    """Audit trail of important status changes (reports, claims, handovers)."""

    class ObjectType(models.TextChoices):
        LOST = "lost", "Lost report"
        FOUND = "found", "Found report"
        CLAIM = "claim", "Claim"

    object_type = models.CharField(max_length=10, choices=ObjectType.choices)
    object_id = models.PositiveIntegerField()
    old_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="status_changes"
    )
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "status history"
        indexes = [models.Index(fields=["object_type", "object_id"], name="history_obj_idx")]

    def __str__(self):
        return f"{self.object_type}#{self.object_id}: {self.old_status} -> {self.new_status}"
