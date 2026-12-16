from django.contrib import admin
from django.urls import include, path

handler403 = "dashboard.views.error_403"
handler404 = "dashboard.views.error_404"

urlpatterns = [
    path("django-admin/", admin.site.urls),  # Super Administrator (Django superuser)
    path("accounts/", include("accounts.urls")),
    path("items/", include("items.urls")),
    path("claims/", include("claims.urls")),
    path("notifications/", include("notifications.urls")),
    path("manage/", include("dashboard.admin_urls")),
    path("", include("dashboard.urls")),
]
