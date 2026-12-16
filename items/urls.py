from django.urls import path, register_converter

from . import views
from .converters import KindConverter

register_converter(KindConverter, "kind")

app_name = "items"

urlpatterns = [
    path("my-reports/", views.my_reports, name="my_reports"),
    path("matches/", views.suggested_matches, name="matches"),
    path("history/", views.recovery_history, name="history"),
    path("<kind:kind>/", views.item_list, name="list"),
    path("<kind:kind>/new/", views.item_create, name="create"),
    path("<kind:kind>/<int:pk>/", views.item_detail, name="detail"),
    path("<kind:kind>/<int:pk>/edit/", views.item_edit, name="edit"),
    path("<kind:kind>/<int:pk>/delete/", views.item_delete, name="delete"),
    path("<kind:kind>/<int:pk>/image/", views.item_image, name="image"),
    path("<kind:kind>/<int:pk>/qr/", views.item_qr, name="qr"),
]
