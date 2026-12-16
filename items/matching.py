"""Smart matching: an explainable, rule-based score from 0 to 100.

Weights (total 100):
    item name similarity ........ 30
    category ..................... 20
    location ..................... 20
    date proximity ............... 15
    description keywords ......... 15

A score is only a SUGGESTION. It is never proof of ownership; an administrator
must still verify every claim.
"""
import re
from difflib import SequenceMatcher

from notifications.models import Notification
from notifications.utils import notify

from .models import ApprovalStatus, FoundItem, ItemMatch, ItemStatus, LostItem

THRESHOLD = 40  # matches below this percentage are not shown
WEIGHTS = {"name": 30, "category": 20, "location": 20, "date": 15, "keywords": 15}

STOP_WORDS = {
    "the", "and", "with", "for", "this", "that", "from", "have", "has", "was", "are", "its", "near", "very",
    "has", "had", "lost", "found", "item", "small", "big", "one", "any", "not", "you", "your", "can", "who",
}


def tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in STOP_WORDS}


def name_score(a, b):
    a, b = (a or "").lower().strip(), (b or "").lower().strip()
    ratio = SequenceMatcher(None, a, b).ratio()
    ta, tb = tokens(a), tokens(b)
    overlap = len(ta & tb) / len(ta | tb) if ta and tb else 0
    return max(ratio, overlap)


def date_points(lost_date, found_date):
    days = (found_date - lost_date).days
    if days < 0:
        return 0, "The item was found before it was reported lost."
    for limit, pts in ((1, 15), (3, 12), (7, 8), (14, 4), (30, 2)):
        if days <= limit:
            return pts, f"Found {days} day(s) after it was lost."
    return 0, f"Found {days} days after it was lost."


def score_pair(lost, found):
    """Return (score, reasons). Each reason: {label, points, max, note}."""
    reasons = []

    ratio = name_score(lost.title, found.title)
    pts = round(ratio * WEIGHTS["name"])
    reasons.append({"label": "Item name", "points": pts, "max": WEIGHTS["name"],
                    "note": f"Names are {round(ratio * 100)}% similar."})

    same_cat = lost.category_id == found.category_id
    reasons.append({"label": "Category", "points": WEIGHTS["category"] if same_cat else 0, "max": WEIGHTS["category"],
                    "note": "Same category." if same_cat else "Different categories."})

    if lost.location_id == found.location_id:
        pts, note = WEIGHTS["location"], "Same campus location."
    elif lost.location.area and lost.location.area == found.location.area:
        pts, note = WEIGHTS["location"] // 2, f"Different spots in the same area ({lost.location.area})."
    else:
        pts, note = 0, "Different locations."
    reasons.append({"label": "Location", "points": pts, "max": WEIGHTS["location"], "note": note})

    pts, note = date_points(lost.lost_date, found.found_date)
    reasons.append({"label": "Date", "points": pts, "max": WEIGHTS["date"], "note": note})

    ta = tokens(lost.description) | tokens(lost.title)
    tb = tokens(found.description) | tokens(found.title)
    shared = ta & tb
    coeff = len(shared) / min(len(ta), len(tb)) if ta and tb else 0
    pts = round(min(coeff, 1) * WEIGHTS["keywords"])
    note = ("Shared keywords: " + ", ".join(sorted(shared)[:6]) + ".") if shared else "No shared keywords."
    reasons.append({"label": "Description keywords", "points": pts, "max": WEIGHTS["keywords"], "note": note})

    return sum(r["points"] for r in reasons), reasons


def _save_match(lost, found):
    score, reasons = score_pair(lost, found)
    if score < THRESHOLD:
        ItemMatch.objects.filter(lost_item=lost, found_item=found).delete()
        return None
    match, created = ItemMatch.objects.update_or_create(
        lost_item=lost, found_item=found, defaults={"score": score, "reasons": reasons}
    )
    if created:
        notify(
            lost.reporter,
            "New possible match for your lost item",
            f'A found report may match "{lost.title}" ({score}% match). This is only a suggestion.',
            Notification.Kind.MATCH,
            "/items/matches/",
        )
    return match


def run_for_item(item):
    """Compare one approved report with every approved, still-active report of the other kind."""
    if item.approval_status != ApprovalStatus.APPROVED or item.status != ItemStatus.ACTIVE:
        return []
    found_qs = FoundItem.objects.filter(approval_status=ApprovalStatus.APPROVED, status=ItemStatus.ACTIVE)
    lost_qs = LostItem.objects.filter(approval_status=ApprovalStatus.APPROVED, status=ItemStatus.ACTIVE)
    results = []
    if item.kind == "lost":
        for found in found_qs.exclude(reporter=item.reporter).select_related("category", "location"):
            results.append(_save_match(item, found))
    else:
        for lost in lost_qs.exclude(reporter=item.reporter).select_related("category", "location"):
            results.append(_save_match(lost, item))
    return [m for m in results if m]
