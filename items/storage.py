from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateMediaStorage(FileSystemStorage):
    """Stores files under MEDIA_ROOT but has no public URL.
    Files are only delivered through Django views that check permissions first."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", settings.MEDIA_ROOT)
        kwargs["base_url"] = None
        super().__init__(*args, **kwargs)

    def url(self, name):
        raise ValueError("Private files have no public URL. Serve them through a permission-checked view.")

    def deconstruct(self):
        return ("items.storage.PrivateMediaStorage", [], {})


def private_storage():
    return PrivateMediaStorage()
