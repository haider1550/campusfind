from django.db import transaction
from django.utils import timezone

from items.models import ItemStatus
from items.services import log_status
from notifications.models import Notification
from notifications.utils import notify

from .models import Claim, Handover


class ClaimStateError(Exception):
    """Raised when an action is not allowed for the claim's current status."""


@transaction.atomic
def submit_claim(claim):
    """Called right after a claim is saved: log it and notify the claimant and the administrators."""
    from accounts.models import User
    from django.db.models import Q

    log_status("claim", claim, "", claim.status, claim.claimant, "Claim submitted")
    notify(claim.claimant, "Claim submitted",
           f'Your claim for "{claim.found_item.title}" was received. An administrator will review it.',
           Notification.Kind.CLAIM_SUBMITTED, claim.get_absolute_url())
    for admin in User.objects.filter(Q(role=User.Role.ADMIN) | Q(is_superuser=True), is_active=True):
        notify(admin, "New claim to review", f'{claim.claimant.display_name} claimed "{claim.found_item.title}".',
               Notification.Kind.NEW_CLAIM, f"/manage/claims/{claim.pk}/")


@transaction.atomic
def start_review(claim, admin_user):
    if claim.status != Claim.Status.PENDING:
        raise ClaimStateError("Only pending claims can be moved to review.")
    old = claim.status
    claim.status = Claim.Status.UNDER_REVIEW
    claim.reviewed_by, claim.reviewed_at = admin_user, timezone.now()
    claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
    log_status("claim", claim, old, claim.status, admin_user, "Review started")
    notify(claim.claimant, "Your claim is under review",
           f'An administrator is verifying your claim for "{claim.found_item.title}".',
           Notification.Kind.CLAIM_REVIEW, claim.get_absolute_url())


@transaction.atomic
def approve_claim(claim, admin_user, notes=""):
    if claim.status not in (Claim.Status.PENDING, Claim.Status.UNDER_REVIEW):
        raise ClaimStateError("Only pending or under-review claims can be approved.")
    found = claim.found_item
    if found.status != ItemStatus.ACTIVE:
        raise ClaimStateError("This found item already has an approved claim or was returned.")
    old = claim.status
    claim.status = Claim.Status.APPROVED
    claim.admin_notes, claim.reviewed_by, claim.reviewed_at = notes, admin_user, timezone.now()
    claim.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
    log_status("claim", claim, old, claim.status, admin_user, notes or "Claim approved")
    found.status = ItemStatus.CLAIMED
    found.save(update_fields=["status", "updated_at"])
    log_status("found", found, ItemStatus.ACTIVE, found.status, admin_user, f"Claim #{claim.pk} approved")
    notify(claim.claimant, "Your claim was approved",
           f'Your claim for "{found.title}" was verified. Please collect the item from the administration office.',
           Notification.Kind.CLAIM_APPROVED, claim.get_absolute_url())
    for other in Claim.objects.filter(found_item=found, status__in=("pending", "under_review")).exclude(pk=claim.pk):
        other.status = Claim.Status.REJECTED
        other.admin_notes = "Another claim for this item was verified first."
        other.reviewed_by, other.reviewed_at = admin_user, timezone.now()
        other.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
        log_status("claim", other, "pending", other.status, admin_user, other.admin_notes)
        notify(other.claimant, "Your claim was rejected", other.admin_notes,
               Notification.Kind.CLAIM_REJECTED, other.get_absolute_url())


@transaction.atomic
def reject_claim(claim, admin_user, notes=""):
    if claim.status not in (Claim.Status.PENDING, Claim.Status.UNDER_REVIEW):
        raise ClaimStateError("Only pending or under-review claims can be rejected.")
    if not notes.strip():
        raise ClaimStateError("Please add a verification note explaining the rejection.")
    old = claim.status
    claim.status = Claim.Status.REJECTED
    claim.admin_notes, claim.reviewed_by, claim.reviewed_at = notes, admin_user, timezone.now()
    claim.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
    log_status("claim", claim, old, claim.status, admin_user, notes)
    notify(claim.claimant, "Your claim was rejected",
           f'Your claim for "{claim.found_item.title}" could not be verified. Note: {notes}',
           Notification.Kind.CLAIM_REJECTED, claim.get_absolute_url())


@transaction.atomic
def record_handover(claim, admin_user, received_by_name, received_student_id="", notes=""):
    if claim.status != Claim.Status.APPROVED:
        raise ClaimStateError("A handover can only be recorded for an approved claim.")
    if Handover.objects.filter(claim=claim).exists():
        raise ClaimStateError("This item has already been handed over.")
    handover = Handover.objects.create(
        claim=claim, handed_over_by=admin_user, received_by_name=received_by_name,
        received_student_id=received_student_id, notes=notes,
    )
    found = claim.found_item
    found.status = ItemStatus.RETURNED
    found.save(update_fields=["status", "updated_at"])
    log_status("found", found, ItemStatus.CLAIMED, found.status, admin_user, "Item handed over")
    log_status("claim", claim, claim.status, claim.status, admin_user, f"Handed over to {received_by_name}")
    lost = claim.lost_item
    if lost and lost.status != ItemStatus.RETURNED:
        old = lost.status
        lost.status = ItemStatus.RETURNED
        lost.save(update_fields=["status", "updated_at"])
        log_status("lost", lost, old, lost.status, admin_user, "Item recovered")
    notify(claim.claimant, "Item recovered!", f'"{found.title}" was handed over to you. Welcome back, your item!',
           Notification.Kind.RECOVERED, "/items/history/")
    if found.reporter_id != claim.claimant_id:
        notify(found.reporter, "Thank you for helping!",
               f'The item you found, "{found.title}", has been returned to its owner.',
               Notification.Kind.RECOVERED, found.get_absolute_url())
    return handover
