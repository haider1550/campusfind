from django import forms
from django.contrib import admin
from django.db import models

from .models import CampusLocation, Category, FoundItem, ItemMatch, LostItem, StatusHistory


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "is_sensitive")


@admin.register(CampusLocation)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "area")


@admin.register(LostItem)
class LostItemAdmin(admin.ModelAdmin):
    formfield_overrides = {models.ImageField: {"widget": forms.FileInput}}
    list_display = ("title", "reporter", "category", "lost_date", "approval_status", "status")
    list_filter = ("approval_status", "status", "category")
    search_fields = ("title", "description")


@admin.register(FoundItem)
class FoundItemAdmin(admin.ModelAdmin):
    formfield_overrides = {models.ImageField: {"widget": forms.FileInput}}
    list_display = ("title", "reporter", "category", "found_date", "approval_status", "status")
    list_filter = ("approval_status", "status", "category")
    search_fields = ("title", "description")


@admin.register(ItemMatch)
class ItemMatchAdmin(admin.ModelAdmin):
    list_display = ("lost_item", "found_item", "score")


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("object_type", "object_id", "old_status", "new_status", "changed_by", "created_at")
    list_filter = ("object_type",)
