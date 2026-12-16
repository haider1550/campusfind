from django import forms
from django.contrib import admin
from django.db import models

from .models import Claim, Handover


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    formfield_overrides = {models.FileField: {"widget": forms.FileInput}}
    list_display = ("id", "found_item", "claimant", "status", "created_at")
    list_filter = ("status",)


@admin.register(Handover)
class HandoverAdmin(admin.ModelAdmin):
    list_display = ("claim", "received_by_name", "handed_over_by", "handed_over_at")
