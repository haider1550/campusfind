from django import forms

from accounts.mixins import BootstrapFormMixin
from items.models import CampusLocation, Category


class ContactForm(BootstrapFormMixin, forms.Form):
    name = forms.CharField(max_length=80)
    email = forms.EmailField()
    subject = forms.CharField(max_length=120)
    message = forms.CharField(widget=forms.Textarea(attrs={"rows": 5}), max_length=2000)


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "icon", "is_sensitive"]


class LocationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CampusLocation
        fields = ["name", "area"]


class AnnouncementForm(BootstrapFormMixin, forms.Form):
    title = forms.CharField(max_length=150)
    message = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), max_length=1000)
