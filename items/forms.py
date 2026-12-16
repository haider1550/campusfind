from django import forms
from django.db.models import Q
from django.utils import timezone

from accounts.mixins import BootstrapFormMixin

from .models import CampusLocation, Category, FoundItem, ItemStatus, LostItem

SORT_CHOICES = [
    ("newest", "Newest first"),
    ("oldest", "Oldest first"),
    ("title", "Name A-Z"),
    ("recent", "Recently reported"),
]


class _ReportForm(BootstrapFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.reporter = kwargs.pop("reporter", None)
        super().__init__(*args, **kwargs)
        self.fields["description"].widget.attrs["rows"] = 3
        self.fields["identifying_details"].widget.attrs["rows"] = 2
        # Plain FileInput: the default widget would ask the private storage for a URL (there is none).
        self.fields["image"].widget = forms.FileInput(attrs={"accept": "image/*", "class": "form-control"})
        self.fields["image"].help_text = (
            "JPG/PNG/WEBP up to 5 MB. Photos of ID cards or documents are hidden from the public automatically."
        )
        self.fields["title"].widget.attrs["placeholder"] = "e.g. Black Casio watch"
        self.fields[self.Meta.model.date_field].widget = forms.DateInput(
            attrs={"type": "date", "max": timezone.localdate().isoformat(), "class": "form-control"}
        )

    def clean(self):
        cleaned = super().clean()
        reporter = self.reporter or getattr(self.instance, "reporter", None)
        title, category = cleaned.get("title"), cleaned.get("category")
        date = cleaned.get(self.Meta.model.date_field)
        if reporter and title and category and date:
            dupes = self.Meta.model.objects.filter(
                reporter=reporter, title__iexact=title, category=category, **{self.Meta.model.date_field: date}
            ).exclude(pk=self.instance.pk)
            if dupes.exists():
                raise forms.ValidationError("You have already submitted a report for this item on this date.")
        return cleaned


class LostItemForm(_ReportForm):
    class Meta:
        model = LostItem
        fields = ["title", "category", "description", "lost_date", "location", "image", "identifying_details"]


class FoundItemForm(_ReportForm):
    class Meta:
        model = FoundItem
        fields = ["title", "category", "description", "found_date", "location", "currently_kept_at",
                  "image", "identifying_details"]


class ItemFilterForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Search by item name..."}))
    category = forms.ModelChoiceField(Category.objects.all(), required=False, empty_label="All categories")
    location = forms.ModelChoiceField(CampusLocation.objects.all(), required=False, empty_label="All locations")
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    status = forms.ChoiceField(required=False, choices=[("", "Any status")] + list(ItemStatus.choices))
    sort = forms.ChoiceField(required=False, choices=SORT_CHOICES)

    def apply(self, qs, date_field):
        if not self.is_valid():
            return qs.order_by("-created_at")
        d = self.cleaned_data
        if d["q"]:
            qs = qs.filter(Q(title__icontains=d["q"]) | Q(description__icontains=d["q"]))
        if d["category"]:
            qs = qs.filter(category=d["category"])
        if d["location"]:
            qs = qs.filter(location=d["location"])
        if d["date_from"]:
            qs = qs.filter(**{f"{date_field}__gte": d["date_from"]})
        if d["date_to"]:
            qs = qs.filter(**{f"{date_field}__lte": d["date_to"]})
        if d["status"]:
            qs = qs.filter(status=d["status"])
        order = {"newest": f"-{date_field}", "oldest": date_field, "title": "title", "recent": "-created_at"}
        return qs.order_by(order.get(d["sort"] or "recent", "-created_at"), "-id")
