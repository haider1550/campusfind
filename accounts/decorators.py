from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def admin_required(view):
    """Only campus administrators (role=admin) and superusers may open the view."""

    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_campus_admin:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper
