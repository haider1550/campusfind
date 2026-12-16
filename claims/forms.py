from django import forms

from accounts.mixins import BootstrapFormMixin
from items.models import LostItem

from .models import Claim, Handover


class ClaimForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Claim
        fields = ["lost_item", "explanation", "private_details", "evidence"]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lost_item"].queryset = LostItem.objects.filter(reporter=user)  # only your own reports
        self.fields["lost_item"].required = False
        self.fields["lost_item"].empty_label = "I have not reported this item as lost"
        self.fields["explanation"].widget.attrs["rows"] = 3
        self.fields["private_details"].widget.attrs["rows"] = 3
        self.fields["evidence"].widget = forms.FileInput(attrs={"accept": "image/*,.pdf", "class": "form-control"})

    def clean_private_details(self):
        text = self.cleaned_data["private_details"].strip()
        if len(text) < 10:
            raise forms.ValidationError("Please give more detail (at least 10 characters) so we can verify ownership.")
        return text


class ReviewForm(BootstrapFormMixin, forms.Form):
    notes = forms.CharField(
        label="Verification notes", required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Required when rejecting. Notes are visible to the claimant.",
    )


class HandoverForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Handover
        fields = ["received_by_name", "received_student_id", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}
