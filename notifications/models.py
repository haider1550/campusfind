from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        MATCH = "match", "New match suggestion"
        CLAIM_SUBMITTED = "claim_submitted", "Claim submitted"
        CLAIM_APPROVED = "claim_approved", "Claim approved"
        CLAIM_REJECTED = "claim_rejected", "Claim rejected"
        CLAIM_REVIEW = "claim_review", "Claim under review"
        REPORT_APPROVED = "report_approved", "Report approved"
        REPORT_REJECTED = "report_rejected", "Report rejected"
        RECOVERED = "recovered", "Item recovered"
        NEW_CLAIM = "new_claim", "New claim to review"
        ANNOUNCEMENT = "announcement", "Announcement"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ANNOUNCEMENT)
    title = models.CharField(max_length=150)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=250, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"], name="notif_user_read_idx")]

    def __str__(self):
        return f"{self.title} -> {self.user}"

    @property
    def icon(self):
        return {
            "match": "bi-stars", "claim_submitted": "bi-send-check", "claim_approved": "bi-patch-check",
            "claim_rejected": "bi-x-octagon", "claim_review": "bi-search", "report_approved": "bi-check2-circle",
            "report_rejected": "bi-slash-circle", "recovered": "bi-trophy", "new_claim": "bi-inbox",
            "announcement": "bi-megaphone",
        }.get(self.kind, "bi-bell")
