from django.urls import path

from . import views

app_name = "claims"

urlpatterns = [
    path("", views.my_claims, name="list"),
    path("new/<int:pk>/", views.claim_create, name="create"),
    path("<int:pk>/", views.claim_detail, name="detail"),
    path("<int:pk>/evidence/", views.claim_evidence, name="evidence"),
]
