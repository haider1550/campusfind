from django import template

register = template.Library()

STATUS_CLASSES = {
    "active": "status-active", "claimed": "status-claimed", "returned": "status-returned",
    "pending": "status-pending", "under_review": "status-under_review", "approved": "status-approved",
    "rejected": "status-rejected",
}


@register.filter
def badge_class(value):
    return STATUS_CLASSES.get(str(value), "text-bg-secondary")


@register.filter
def score_class(score):
    score = int(score)
    return "bg-success" if score >= 70 else "bg-warning" if score >= 55 else "bg-info"


@register.filter
def percent(points, maximum):
    try:
        return round(int(points) * 100 / int(maximum))
    except (ValueError, ZeroDivisionError):
        return 0
