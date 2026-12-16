"""Business logic shared by several views (kept out of views so it is easy to test)."""
from django.db import transaction

from notifications.models import Notification
from notifications.utils import notify

from . import matching
from .models import ApprovalStatus, StatusHistory


def log_status(object_type, obj, old, new, user=None, note=""):
    return StatusHistory.objects.create(
        object_type=object_type, object_id=obj.pk, old_status=old or "", new_status=new,
        changed_by=user, note=note[:300],
    )


@transaction.atomic
def approve_report(item, admin_user, note=""):
    old = item.approval_status
    item.approval_status = ApprovalStatus.APPROVED
    item.admin_note = note[:250]
    item.save(update_fields=["approval_status", "admin_note", "updated_at"])
    log_status(item.kind, item, old, item.approval_status, admin_user, note or "Report approved")
    if item.reporter_id != admin_user.id:
        notify(item.reporter, "Your report was approved",
               f'"{item.title}" is now visible on CampusFind.', Notification.Kind.REPORT_APPROVED, item.get_absolute_url())
    matching.run_for_item(item)
    return item


@transaction.atomic
def reject_report(item, admin_user, note=""):
    old = item.approval_status
    item.approval_status = ApprovalStatus.REJECTED
    item.admin_note = note[:250]
    item.save(update_fields=["approval_status", "admin_note", "updated_at"])
    log_status(item.kind, item, old, item.approval_status, admin_user, note or "Report rejected")
    notify(item.reporter, "Your report was rejected",
           f'"{item.title}" was not approved.' + (f" Reason: {note}" if note else ""),
           Notification.Kind.REPORT_REJECTED, item.get_absolute_url())
    return item
