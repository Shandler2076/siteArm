from django.contrib.auth import views as auth_views
from django.urls import path

from apps.comptes import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("site/", views.accueil_du_site, name="accueil_du_site"),
    path("protection-des-donnees/", views.protection_donnees, name="protection_donnees"),
    path("aide/", views.aide, name="aide"),
    path("a-propos/", views.a_propos, name="a_propos"),
    path("aide/<slug:slug>/", views.fiche_aide, name="fiche_aide"),
    path("connexion/", views.Connexion.as_view(), name="connexion"),
    path("parametres/", views.parametres, name="parametres"),
    path("mot-de-passe/changer/", views.ChangerMotDePasse.as_view(), name="changer_mot_de_passe"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
]
