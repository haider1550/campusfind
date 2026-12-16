import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse

from items.models import FoundItem, LostItem
from items.storage import private_storage
from items.validators import validate_evidence_file


def evidence_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"evidence/{uuid.uuid4().hex}.{ext}"


class Claim(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        UNDER_REVIEW = "under_review", "Under Review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    ACTIVE_STATUSES = ("pending", "under_review", "approved")

    found_item = models.ForeignKey(FoundItem, on_delete=models.CASCADE, related_name="claims")
    claimant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="claims")
    lost_item = models.ForeignKey(
        LostItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="claims",
        help_text="Optional: link the lost report you submitted for this item.",
    )
    explanation = models.TextField("Why is this yours?")
    private_details = models.TextField(
        "Private identifying information",
        help_text="Details only the owner would know: serial number, wallpaper, contents, scratches...",
    )
    evidence = models.FileField(
        upload_to=evidence_path, storage=private_storage, blank=True, validators=[validate_evidence_file],
        help_text="Optional photo of a receipt, box, or similar proof (image or PDF, max 5 MB).",
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING, db_index=True)
    admin_notes = models.TextField("Verification notes", blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_claims"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["claimant", "found_item"],
                condition=Q(status__in=["pending", "under_review", "approved"]),
                name="uniq_active_claim_per_user_item",
            )
        ]

    def __str__(self):
        return f"Claim #{self.pk} on {self.found_item}"

    def get_absolute_url(self):
        return reverse("claims:detail", args=[self.pk])

    @property
    def has_handover(self):
        return hasattr(self, "handover")


class Handover(models.Model):
    claim = models.OneToOneField(Claim, on_delete=models.CASCADE, related_name="handover")
    handed_over_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="handovers_made"
    )
    received_by_name = models.CharField(max_length=120)
    received_student_id = models.CharField("Receiver's ID checked", max_length=40, blank=True)
    notes = models.TextField(blank=True)
    handed_over_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-handed_over_at"]

    def __str__(self):
        return f"Handover of {self.claim.found_item} to {self.received_by_name}"
