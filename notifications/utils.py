from .models import Notification


def notify(user, title, message="", kind=Notification.Kind.ANNOUNCEMENT, link=""):
    """Create an in-app notification for one user."""
    return Notification.objects.create(user=user, title=title, message=message, kind=kind, link=link)
