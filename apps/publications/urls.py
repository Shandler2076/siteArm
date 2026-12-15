from django.urls import path

from apps.publications import views

app_name = "publications"

urlpatterns = [
    path("accueil/photos/<int:pk>/", views.photo, name="photo"),
    path("informations/", views.informations, name="informations"),
    path("informations/<int:pk>/", views.information, name="information"),
    path("informations/<int:pk>/image/", views.information_image, name="information_image"),
    path(
        "informations/<int:pk>/document/", views.information_document, name="information_document"
    ),
    path("publications/photos/", views.gestion_photos, name="gestion_photos"),
    path("publications/informations/", views.gestion_informations, name="gestion_informations"),
    path(
        "publications/informations/<int:pk>/",
        views.gestion_information,
        name="gestion_information",
    ),
]
