from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.shortcuts import redirect, render

from claims.models import Claim
from items.matching import THRESHOLD
from items.models import ApprovalStatus, FoundItem, ItemMatch, ItemStatus, LostItem

from .forms import ContactForm
from .stats import monthly_counts


# ------------------------------------------------------------------ public pages
def home(request):
    approved = ApprovalStatus.APPROVED
    ctx = {
        "recent_lost": LostItem.objects.filter(approval_status=approved).select_related("category", "location")[:3],
        "recent_found": FoundItem.objects.filter(approval_status=approved).select_related("category", "location")[:3],
        "stat_returned": FoundItem.objects.filter(status=ItemStatus.RETURNED).count(),
        "stat_found": FoundItem.objects.filter(approval_status=approved).count(),
        "stat_lost": LostItem.objects.filter(approval_status=approved).count(),
    }
    return render(request, "dashboard/home.html", ctx)


def about(request):
    return render(request, "dashboard/about.html")


def how_it_works(request):
    return render(request, "dashboard/how_it_works.html")


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        send_mail(f"[CampusFind contact] {d['subject']}", f"From: {d['name']} <{d['email']}>\n\n{d['message']}",
                  settings.DEFAULT_FROM_EMAIL, [settings.CONTACT_EMAIL])
        messages.success(request, "Thanks! Your message was sent. We will reply by email.")
        return redirect("dashboard:contact")
    return render(request, "dashboard/contact.html", {"form": form})


def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


# ------------------------------------------------------------------ student dashboard
@login_required
def role_redirect(request):
    """After login: administrators go to the admin dashboard, students to theirs."""
    return redirect("admin_panel:dashboard" if request.user.is_campus_admin else "dashboard:student")


@login_required
def student_dashboard(request):
    user = request.user
    if user.is_campus_admin:
        return redirect("admin_panel:dashboard")
    lost, found, claims = user.lostitems.all(), user.founditems.all(), user.claims.all()

    activity = []
    for obj in lost.select_related("category")[:5]:
        activity.append({"when": obj.created_at, "icon": "bi-search", "text": f'Reported lost: {obj.title}', "url": obj.get_absolute_url(), "status": obj.approval_status})
    for obj in found.select_related("category")[:5]:
        activity.append({"when": obj.created_at, "icon": "bi-box2-heart", "text": f'Reported found: {obj.title}', "url": obj.get_absolute_url(), "status": obj.approval_status})
    for obj in claims.select_related("found_item")[:5]:
        activity.append({"when": obj.created_at, "icon": "bi-patch-question", "text": f'Claim for {obj.found_item.title}', "url": obj.get_absolute_url(), "status": obj.status})
    activity.sort(key=lambda a: a["when"], reverse=True)

    matches = ItemMatch.objects.filter(
        lost_item__reporter=user, lost_item__approval_status=ApprovalStatus.APPROVED, lost_item__status=ItemStatus.ACTIVE,
        found_item__approval_status=ApprovalStatus.APPROVED, found_item__status=ItemStatus.ACTIVE, score__gte=THRESHOLD,
    ).select_related("lost_item", "found_item__category", "found_item__location")[:3]

    labels, lost_counts = monthly_counts(lost)
    _, found_counts = monthly_counts(found)
    status_counts = [
        lost.filter(status=ItemStatus.ACTIVE).count() + found.filter(status=ItemStatus.ACTIVE).count(),
        lost.filter(status=ItemStatus.RETURNED).count() + found.filter(status=ItemStatus.RETURNED).count(),
        claims.filter(status__in=["pending", "under_review"]).count(),
    ]
    ctx = {
        "total_lost": lost.count(), "total_found": found.count(),
        "active_claims": claims.filter(status__in=["pending", "under_review"]).count(),
        "recovered": lost.filter(status=ItemStatus.RETURNED).count(),
        "activity": activity[:6], "matches": matches, "threshold": THRESHOLD,
        "recent_notifications": user.notifications.all()[:4],
        "charts": {
            "monthly": {"labels": labels, "lost": lost_counts, "found": found_counts},
            "status": {"labels": ["Open reports", "Recovered", "Claims in progress"], "values": status_counts},
        },
    }
    return render(request, "dashboard/student_dashboard.html", ctx)
