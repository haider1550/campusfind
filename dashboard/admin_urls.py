from django.urls import path

from . import admin_views as v

app_name = "admin_panel"

urlpatterns = [
    path("", v.dashboard, name="dashboard"),
    path("analytics/", v.analytics, name="analytics"),
    path("students/", v.students, name="students"),
    path("students/<int:pk>/toggle/", v.student_toggle, name="student_toggle"),
    path("reports/<slug:kind>/", v.items, name="items"),
    path("reports/<slug:kind>/<int:pk>/action/", v.item_action, name="item_action"),
    path("claims/", v.claims, name="claims"),
    path("claims/<int:pk>/", v.claim_review, name="claim_review"),
    path("handovers/", v.handovers, name="handovers"),
    path("catalog/<slug:slug>/", v.catalog_list, name="catalog"),
    path("catalog/<slug:slug>/new/", v.catalog_form, name="catalog_new"),
    path("catalog/<slug:slug>/<int:pk>/edit/", v.catalog_form, name="catalog_edit"),
    path("catalog/<slug:slug>/<int:pk>/delete/", v.catalog_delete, name="catalog_delete"),
    path("notifications/", v.notifications_manage, name="notifications"),
]
