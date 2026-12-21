"""Génération de la mémoire des mandats (diagnostic du 17/12/2026, P2 et N4).

Les mandats d'un compte sont lus une fois par requête (`perimetre.mandats_du_compte`) et
oubliés dès que cette génération change. Elle change :
- par signal, à chaque enregistrement ou effacement d'un Mandat, d'une Fonction ou d'un Membre ;
- par `OubliMandatsQuerySet`, à chaque changement EN MASSE (update, bulk_create, bulk_update),
  que les signaux ne voient pas (N4).
Aucun import de modèle ici : `membres.models` l'utilise sans dépendre de `bureaux`.
"""

from django.db import models

_generation = 0


def generation() -> int:
    return _generation


def oublier_mandats_memorises(*args, **kwargs) -> None:
    global _generation
    _generation += 1


class OubliMandatsQuerySet(models.QuerySet):
    """QuerySet des modèles dont dépendent les droits : tout changement en masse fait oublier
    les mandats mémorisés."""

    def update(self, **kwargs):
        n = super().update(**kwargs)
        oublier_mandats_memorises()
        return n

    def bulk_create(self, *args, **kwargs):
        objets = super().bulk_create(*args, **kwargs)
        oublier_mandats_memorises()
        return objets

    def bulk_update(self, *args, **kwargs):
        n = super().bulk_update(*args, **kwargs)
        oublier_mandats_memorises()
        return n
