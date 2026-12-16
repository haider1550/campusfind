import mimetypes

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.views.decorators.http import require_POST

from . import services
from .forms import FoundItemForm, ItemFilterForm, LostItemForm
from .matching import THRESHOLD
from .models import ApprovalStatus, FoundItem, ItemMatch, ItemStatus, LostItem, StatusHistory
from .qr import make_qr_png

MODELS = {"lost": LostItem, "found": FoundItem}
FORMS = {"lost": LostItemForm, "found": FoundItemForm}


def _model(kind):
    return MODELS[kind]  # the URL converter only allows lost|found


def _is_admin(user):
    return user.is_authenticated and user.is_campus_admin


def _can_see(user, item):
    """Approved reports are public; others only for their reporter and administrators."""
    return item.is_public or (user.is_authenticated and (user == item.reporter or user.is_campus_admin))


def _get_visible(request, kind, pk):
    item = get_object_or_404(_model(kind).objects.select_related("category", "location", "reporter"), pk=pk)
    if not _can_see(request.user, item):
        raise Http404
    return item


def _get_owned(request, kind, pk):
    """Only the reporter can edit / delete their own report."""
    return get_object_or_404(_model(kind), pk=pk, reporter=request.user)


# ------------------------------------------------------------------ browse
def item_list(request, kind):
    Model = _model(kind)
    qs = Model.objects.filter(approval_status=ApprovalStatus.APPROVED).select_related("category", "location")
    form = ItemFilterForm(request.GET or None)
    qs = form.apply(qs, Model.date_field)
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "items/list.html", {
        "kind": kind, "page_obj": page, "filter_form": form, "querystring": params.urlencode(),
        "total": page.paginator.count,
    })


def item_detail(request, kind, pk):
    from claims.models import Claim

    item = _get_visible(request, kind, pk)
    user = request.user
    is_owner = user.is_authenticated and user == item.reporter
    is_admin = _is_admin(user)
    ctx = {
        "kind": kind, "item": item, "is_owner": is_owner, "is_admin": is_admin,
        "show_private": is_owner or is_admin,
        "can_manage": is_owner and item.status == ItemStatus.ACTIVE,
        "qr_url": request.build_absolute_uri(item.get_absolute_url()),
    }
    if kind == "found" and user.is_authenticated and not is_owner:
        ctx["my_claim"] = Claim.objects.filter(found_item=item, claimant=user).exclude(status="rejected").first()
        ctx["can_claim"] = item.is_public and item.status == ItemStatus.ACTIVE and not ctx["my_claim"]
    if kind == "found" and not user.is_authenticated:
        ctx["can_claim"] = item.is_public and item.status == ItemStatus.ACTIVE
    if is_owner or is_admin:
        ctx["history"] = StatusHistory.objects.filter(object_type=kind, object_id=item.pk)[:10]
    if kind == "lost" and is_owner:
        ctx["matches"] = item.matches.filter(
            score__gte=THRESHOLD, found_item__approval_status=ApprovalStatus.APPROVED,
            found_item__status=ItemStatus.ACTIVE).select_related("found_item__category", "found_item__location")[:5]
    return render(request, "items/detail.html", ctx)


# ------------------------------------------------------------------ create / edit / delete
@login_required
def item_create(request, kind):
    form = FORMS[kind](request.POST or None, request.FILES or None, reporter=request.user)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.reporter = request.user
        item.save()
        services.log_status(kind, item, "", item.approval_status, request.user, "Report submitted")
        if request.user.is_campus_admin:
            services.approve_report(item, request.user, "Auto-approved (submitted by administrator)")
            messages.success(request, "Report published.")
        else:
            messages.success(request, "Report submitted! It will appear publicly once an administrator approves it.")
        return redirect(item.get_absolute_url())
    return render(request, "items/form.html", {"form": form, "kind": kind, "editing": False})


@login_required
def item_edit(request, kind, pk):
    item = _get_owned(request, kind, pk)
    if item.status != ItemStatus.ACTIVE:
        messages.error(request, "This report can no longer be edited.")
        return redirect(item.get_absolute_url())
    form = FORMS[kind](request.POST or None, request.FILES or None, instance=item, reporter=request.user)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        was_public = item.approval_status == ApprovalStatus.APPROVED
        if was_public and not request.user.is_campus_admin:
            item.approval_status = ApprovalStatus.PENDING  # edits must be re-approved
        elif item.approval_status == ApprovalStatus.REJECTED:
            item.approval_status = ApprovalStatus.PENDING
        item.save()
        services.log_status(kind, item, "", item.approval_status, request.user, "Report edited")
        messages.success(request, "Report updated." + (" It needs admin approval again." if item.approval_status == "pending" else ""))
        return redirect(item.get_absolute_url())
    return render(request, "items/form.html", {"form": form, "kind": kind, "editing": True, "item": item})


@login_required
def item_delete(request, kind, pk):
    item = _get_owned(request, kind, pk)
    if item.status != ItemStatus.ACTIVE or (kind == "found" and item.claims.exists()):
        messages.error(request, "This report cannot be deleted because it is part of a claim or already closed.")
        return redirect(item.get_absolute_url())
    if request.method == "POST":
        item.delete()
        messages.success(request, "Report deleted.")
        return redirect("items:my_reports")
    return render(request, "items/confirm_delete.html", {"item": item, "kind": kind})


# ------------------------------------------------------------------ student lists
@login_required
def my_reports(request):
    lost = request.user.lostitems.select_related("category", "location")
    found = request.user.founditems.select_related("category", "location")
    return render(request, "items/my_reports.html", {"lost_items": lost, "found_items": found})


@login_required
def suggested_matches(request):
    matches = ItemMatch.objects.filter(
        lost_item__reporter=request.user, lost_item__approval_status=ApprovalStatus.APPROVED,
        lost_item__status=ItemStatus.ACTIVE, found_item__approval_status=ApprovalStatus.APPROVED,
        found_item__status=ItemStatus.ACTIVE, score__gte=THRESHOLD,
    ).select_related("lost_item", "found_item__category", "found_item__location")
    return render(request, "items/matches.html", {"matches": matches, "threshold": THRESHOLD})


@login_required
def recovery_history(request):
    from claims.models import Handover

    recovered_lost = request.user.lostitems.filter(status=ItemStatus.RETURNED).select_related("category", "location")
    handovers = Handover.objects.filter(claim__claimant=request.user).select_related("claim__found_item", "claim__lost_item")
    helped = request.user.founditems.filter(status=ItemStatus.RETURNED).select_related("category", "location")
    return render(request, "items/history.html", {"recovered_lost": recovered_lost, "handovers": handovers, "helped": helped})


# ------------------------------------------------------------------ files
def item_image(request, kind, pk):
    """Serve an item photo only if the viewer may see it. Sensitive categories are hidden from the public."""
    item = _get_visible(request, kind, pk)
    if not item.image:
        raise Http404
    privileged = request.user.is_authenticated and (request.user == item.reporter or request.user.is_campus_admin)
    if item.category.is_sensitive and not privileged:
        return redirect(static("images/private-item.svg"))
    content_type = mimetypes.guess_type(item.image.name)[0] or "application/octet-stream"
    response = FileResponse(item.image.open("rb"), content_type=content_type)
    response["Cache-Control"] = "private, max-age=300"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def item_qr(request, kind, pk):
    item = _get_visible(request, kind, pk)
    url = request.build_absolute_uri(item.get_absolute_url())
    response = HttpResponse(make_qr_png(url), content_type="image/png")
    if request.GET.get("download"):
        response["Content-Disposition"] = f'attachment; filename="campusfind-{kind}-{item.pk}-qr.png"'
    return response
