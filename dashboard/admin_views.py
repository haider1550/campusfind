"""Administrator panel (everything here requires role=admin or superuser)."""
from django.contrib import messages
from django.db.models import Count, ProtectedError, Q, Max
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from accounts.models import User
from claims import services as claim_services
from claims.forms import HandoverForm, ReviewForm
from claims.models import Claim, Handover
from items import services as item_services
from items.models import ApprovalStatus, CampusLocation, Category, FoundItem, ItemStatus, LostItem, StatusHistory
from notifications.models import Notification

from .forms import AnnouncementForm, CategoryForm, LocationForm
from .stats import monthly_counts

KINDS = {"lost": LostItem, "found": FoundItem}


def _kind(kind):
    if kind not in KINDS:
        raise Http404
    return KINDS[kind]


def _chart_data():
    labels, lost_counts = monthly_counts(LostItem.objects.all())
    _, found_counts = monthly_counts(FoundItem.objects.all())
    top = (LostItem.objects.values("category__name").annotate(c=Count("id")).order_by("-c")[:6])
    claim_status = {r["status"]: r["c"] for r in Claim.objects.values("status").annotate(c=Count("id"))}
    return {
        "monthly": {"labels": labels, "lost": lost_counts, "found": found_counts},
        "categories": {"labels": [r["category__name"] for r in top], "values": [r["c"] for r in top]},
        "claims": {
            "labels": [label for _, label in Claim.Status.choices],
            "values": [claim_status.get(v, 0) for v, _ in Claim.Status.choices],
        },
    }


def _summary():
    return {
        "students": User.objects.filter(role=User.Role.STUDENT).count(),
        "lost": LostItem.objects.count(), "found": FoundItem.objects.count(),
        "pending_claims": Claim.objects.filter(status__in=["pending", "under_review"]).count(),
        "approved_claims": Claim.objects.filter(status="approved").count(),
        "recovered": Handover.objects.count(),
        "pending_reports": LostItem.objects.filter(approval_status="pending").count()
        + FoundItem.objects.filter(approval_status="pending").count(),
    }


@admin_required
def dashboard(request):
    ctx = {
        "s": _summary(), "charts": _chart_data(),
        "pending_claims": Claim.objects.filter(status__in=["pending", "under_review"]).select_related("found_item", "claimant")[:5],
        "pending_lost": LostItem.objects.filter(approval_status="pending").select_related("reporter")[:5],
        "pending_found": FoundItem.objects.filter(approval_status="pending").select_related("reporter")[:5],
    }
    return render(request, "admin_panel/dashboard.html", ctx)


@admin_required
def analytics(request):
    s = _summary()
    total_reports = s["lost"] + s["found"]
    top_locations = (
        LostItem.objects.values("location__name").annotate(c=Count("id")).order_by("-c")[:5]
    )
    ctx = {
        "s": s, "charts": _chart_data(), "top_locations": top_locations,
        "recovery_rate": round(s["recovered"] * 100 / s["found"]) if s["found"] else 0,
        "total_reports": total_reports,
    }
    return render(request, "admin_panel/analytics.html", ctx)


# ------------------------------------------------------------------ students
@admin_required
def students(request):
    qs = User.objects.filter(role=User.Role.STUDENT).select_related("profile").annotate(
        lost_count=Count("lostitems", distinct=True), found_count=Count("founditems", distinct=True),
        claim_count=Count("claims", distinct=True),
    ).order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q)
                       | Q(last_name__icontains=q) | Q(profile__student_id__icontains=q))
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "admin_panel/students.html", {"page_obj": page, "q": q})


@admin_required
@require_POST
def student_toggle(request, pk):
    student = get_object_or_404(User, pk=pk, role=User.Role.STUDENT)
    student.is_active = not student.is_active
    student.save(update_fields=["is_active"])
    messages.success(request, f"{student.display_name} was {'activated' if student.is_active else 'deactivated'}.")
    return redirect("admin_panel:students")


# ------------------------------------------------------------------ reports
@admin_required
def items(request, kind):
    Model = _kind(kind)
    qs = Model.objects.select_related("category", "location", "reporter")
    approval = request.GET.get("approval", "")
    if approval in ApprovalStatus.values:
        qs = qs.filter(approval_status=approval)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(reporter__username__icontains=q))
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "admin_panel/items.html", {
        "kind": kind, "page_obj": page, "approval": approval, "q": q, "approval_choices": ApprovalStatus.choices,
    })


@admin_required
@require_POST
def item_action(request, kind, pk):
    item = get_object_or_404(_kind(kind), pk=pk)
    action = request.POST.get("action")
    note = request.POST.get("note", "").strip()
    if action == "approve":
        item_services.approve_report(item, request.user, note)
        messages.success(request, f'"{item.title}" approved and published.')
    elif action == "reject":
        item_services.reject_report(item, request.user, note)
        messages.warning(request, f'"{item.title}" rejected.')
    elif action == "remove":
        if kind == "found" and item.claims.exists():
            messages.error(request, "This found item has claims and cannot be removed.")
        else:
            title = item.title
            item.delete()
            messages.success(request, f'"{title}" was removed.')
    else:
        messages.error(request, "Unknown action.")
    from django.utils.http import url_has_allowed_host_and_scheme

    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("admin_panel:items", kind=kind)


# ------------------------------------------------------------------ claims
@admin_required
def claims(request):
    qs = Claim.objects.select_related("found_item", "claimant", "lost_item")
    status = request.GET.get("status", "")
    if status in Claim.Status.values:
        qs = qs.filter(status=status)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(found_item__title__icontains=q) | Q(claimant__username__icontains=q))
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "admin_panel/claims.html", {
        "page_obj": page, "status": status, "q": q, "status_choices": Claim.Status.choices,
    })


@admin_required
def claim_review(request, pk):
    claim = get_object_or_404(Claim.objects.select_related("found_item__category", "found_item__location",
                                                          "found_item__reporter", "lost_item", "claimant__profile"), pk=pk)
    review_form = ReviewForm(request.POST or None)
    handover_form = HandoverForm(request.POST or None, prefix="h")
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "review":
                claim_services.start_review(claim, request.user)
                messages.success(request, "Claim moved to Under Review.")
            elif action in ("approve", "reject") and review_form.is_valid():
                notes = review_form.cleaned_data["notes"]
                (claim_services.approve_claim if action == "approve" else claim_services.reject_claim)(claim, request.user, notes)
                messages.success(request, f"Claim {action}d.")
            elif action == "handover" and handover_form.is_valid():
                d = handover_form.cleaned_data
                claim_services.record_handover(claim, request.user, d["received_by_name"], d["received_student_id"], d["notes"])
                messages.success(request, "Handover recorded. The item is marked as returned.")
            else:
                messages.error(request, "Please check the form and try again.")
                raise ValueError
        except claim_services.ClaimStateError as exc:
            messages.error(request, str(exc))
        except ValueError:
            pass
        else:
            return redirect("admin_panel:claim_review", pk=claim.pk)
    match = claim.lost_item.matches.filter(found_item=claim.found_item).first() if claim.lost_item else None
    history = StatusHistory.objects.filter(object_type="claim", object_id=claim.pk)
    handover = getattr(claim, "handover", None)
    return render(request, "admin_panel/claim_review.html", {
        "claim": claim, "review_form": review_form, "handover_form": handover_form,
        "match": match, "history": history, "handover": handover,
    })


@admin_required
def handovers(request):
    page = Paginator(Handover.objects.select_related("claim__found_item", "claim__claimant", "handed_over_by"), 15).get_page(request.GET.get("page"))
    return render(request, "admin_panel/handovers.html", {"page_obj": page})


# ------------------------------------------------------------------ categories & locations
CATALOG = {
    "categories": {"model": Category, "form": CategoryForm, "title": "Categories", "singular": "category",
                   "columns": ["name", "icon", "is_sensitive"]},
    "locations": {"model": CampusLocation, "form": LocationForm, "title": "Campus Locations", "singular": "location",
                  "columns": ["name", "area"]},
}


def _catalog(slug):
    if slug not in CATALOG:
        raise Http404
    return CATALOG[slug]


@admin_required
def catalog_list(request, slug):
    cfg = _catalog(slug)
    rows = []
    for obj in cfg["model"].objects.annotate(lost_n=Count("lostitems", distinct=True), found_n=Count("founditems", distinct=True)):
        rows.append({"obj": obj, "cells": [getattr(obj, c) for c in cfg["columns"]], "uses": obj.lost_n + obj.found_n})
    headers = [c.replace("_", " ").title() for c in cfg["columns"]]
    return render(request, "admin_panel/catalog_list.html", {"slug": slug, "cfg": cfg, "rows": rows, "headers": headers})


@admin_required
def catalog_form(request, slug, pk=None):
    cfg = _catalog(slug)
    instance = get_object_or_404(cfg["model"], pk=pk) if pk else None
    form = cfg["form"](request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{cfg['singular'].title()} saved.")
        return redirect("admin_panel:catalog", slug=slug)
    return render(request, "admin_panel/catalog_form.html", {"slug": slug, "cfg": cfg, "form": form, "editing": bool(pk)})


@admin_required
@require_POST
def catalog_delete(request, slug, pk):
    cfg = _catalog(slug)
    obj = get_object_or_404(cfg["model"], pk=pk)
    try:
        obj.delete()
        messages.success(request, f"{cfg['singular'].title()} deleted.")
    except ProtectedError:
        messages.error(request, f"This {cfg['singular']} is used by existing reports and cannot be deleted.")
    return redirect("admin_panel:catalog", slug=slug)


# ------------------------------------------------------------------ notifications
@admin_required
def notifications_manage(request):
    form = AnnouncementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        students_qs = User.objects.filter(role=User.Role.STUDENT, is_active=True)
        Notification.objects.bulk_create([
            Notification(user=u, kind=Notification.Kind.ANNOUNCEMENT, title=d["title"], message=d["message"])
            for u in students_qs
        ])
        messages.success(request, f"Announcement sent to {students_qs.count()} students.")
        return redirect("admin_panel:notifications")
    sent = (Notification.objects.filter(kind=Notification.Kind.ANNOUNCEMENT)
            .values("title", "message").annotate(n=Count("id"), last=Max("created_at")).order_by("-last")[:10])
    return render(request, "admin_panel/notifications.html", {"form": form, "sent": sent})
