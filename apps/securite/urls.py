from django.urls import path

from apps.securite import views

app_name = "securite"

urlpatterns = [
    path("activer/", views.activer, name="activer"),
    path("code/", views.code, name="code"),
    path("sante/", views.sante, name="sante"),
    path("copie-recue/", views.copie_recue, name="copie_recue"),
]
