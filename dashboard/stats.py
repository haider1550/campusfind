"""Helpers that build the numbers used by dashboards and Chart.js charts."""
import datetime
from collections import Counter

from django.utils import timezone


def last_months(n=6):
    today = timezone.localdate().replace(day=1)
    months = []
    y, m = today.year, today.month
    for _ in range(n):
        months.append(datetime.date(y, m, 1))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(months))


def monthly_counts(qs, n=6, field="created_at"):
    """Return (labels, counts) for the last n months.

    The grouping is done in Python on purpose: MySQL needs its time-zone tables loaded before
    Django's database-side date functions (TruncMonth, __date) work, so this stays portable.
    """
    months = last_months(n)
    start = timezone.make_aware(datetime.datetime.combine(months[0], datetime.time.min))
    counts = Counter()
    for stamp in qs.filter(**{f"{field}__gte": start}).values_list(field, flat=True):
        local = timezone.localtime(stamp)
        counts[(local.year, local.month)] += 1
    return [m.strftime("%b %Y") for m in months], [counts.get((m.year, m.month), 0) for m in months]