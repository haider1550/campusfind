import os

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
EVIDENCE_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf"}


def _check_size(f):
    limit = getattr(settings, "MAX_UPLOAD_SIZE", 5 * 1024 * 1024)
    if f.size > limit:
        raise ValidationError(f"File is too large. Maximum size is {limit // (1024 * 1024)} MB.")


def validate_image_file(f):
    """Extension, size, and a real Pillow check so renamed non-images are rejected."""
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError("Upload a JPG, PNG, WEBP or GIF image.")
    _check_size(f)
    try:
        f.seek(0)
        Image.open(f).verify()
    except Exception:
        raise ValidationError("This file is not a valid image.")
    finally:
        f.seek(0)


def validate_evidence_file(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in EVIDENCE_EXTENSIONS:
        raise ValidationError("Evidence must be an image (JPG, PNG, WEBP, GIF) or a PDF.")
    _check_size(f)
    if ext == ".pdf":
        f.seek(0)
        head = f.read(5)
        f.seek(0)
        if head != b"%PDF-":
            raise ValidationError("This file is not a valid PDF.")
    else:
        validate_image_file(f)
