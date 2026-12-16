import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from items.models import ApprovalStatus, FoundItem, ItemStatus, StatusHistory

from . import services
from .forms import ClaimForm
from .models import Claim


def _own_or_admin_claim(request, pk):
    """Claims are private: only the claimant and administrators can open them (others get a 404)."""
    qs = Claim.objects.select_related("found_item", "lost_item", "claimant")
    if not request.user.is_campus_admin:
        qs = qs.filter(claimant=request.user)
    return get_object_or_404(qs, pk=pk)


@login_required
def claim_create(request, pk):
    found = get_object_or_404(FoundItem, pk=pk, approval_status=ApprovalStatus.APPROVED)
    if found.reporter_id == request.user.id:
        messages.error(request, "You cannot claim an item that you reported as found.")
        return redirect(found.get_absolute_url())
    if found.status != ItemStatus.ACTIVE:
        messages.error(request, "This item is no longer open for claims.")
        return redirect(found.get_absolute_url())
    if Claim.objects.filter(found_item=found, claimant=request.user, status__in=Claim.ACTIVE_STATUSES).exists():
        messages.info(request, "You already have an active claim for this item.")
        return redirect("claims:list")

    initial = {}
    if request.GET.get("lost", "").isdigit():
        initial["lost_item"] = request.GET["lost"]
    form = ClaimForm(request.POST or None, request.FILES or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        claim = form.save(commit=False)
        claim.found_item, claim.claimant = found, request.user
        claim.save()
        services.submit_claim(claim)
        messages.success(request, "Claim submitted. You can track its status here.")
        return redirect(claim.get_absolute_url())
    return render(request, "claims/form.html", {"form": form, "found": found})


@login_required
def my_claims(request):
    claims = request.user.claims.select_related("found_item", "lost_item")
    return render(request, "claims/my_claims.html", {"claims": claims})


@login_required
def claim_detail(request, pk):
    claim = _own_or_admin_claim(request, pk)
    history = StatusHistory.objects.filter(object_type="claim", object_id=claim.pk)
    return render(request, "claims/detail.html", {"claim": claim, "history": history})


@login_required
def claim_evidence(request, pk):
    claim = _own_or_admin_claim(request, pk)
    if not claim.evidence:
        raise Http404
    content_type = mimetypes.guess_type(claim.evidence.name)[0] or "application/octet-stream"
    response = FileResponse(claim.evidence.open("rb"), content_type=content_type)
    response["Content-Disposition"] = f'inline; filename="evidence-{claim.pk}{claim.evidence.name[claim.evidence.name.rfind("."):]}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
