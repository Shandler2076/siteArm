"""Liste publique du territoire (28/12/2026) : régions, circuits et paroisses ouvertes, sans
connexion. Seulement des noms d'unités : aucune donnée de personne."""

from django.db.models import Count, Prefetch, Q
from django.shortcuts import render

from apps.organisation.models import Circuit, Paroisse, Region

VUES = {"regions": "Régions", "circuits": "Circuits", "paroisses": "Paroisses"}


def territoire(request):
    vue = request.GET.get("vue")
    if vue not in VUES:
        vue = "regions"
    circuits_ouverts = Circuit.objects.filter(active=True).order_by("nom")
    paroisses_ouvertes = Paroisse.objects.filter(active=True).order_by("nom")
    if vue == "paroisses":
        circuits_ouverts = circuits_ouverts.prefetch_related(
            Prefetch("paroisses", queryset=paroisses_ouvertes, to_attr="ouvertes")
        )
    regions = (
        Region.objects.filter(active=True)
        .order_by("code")
        .annotate(
            nb_circuits=Count("circuits", filter=Q(circuits__active=True), distinct=True),
            nb_paroisses=Count(
                "circuits__paroisses",
                filter=Q(circuits__active=True, circuits__paroisses__active=True),
                distinct=True,
            ),
        )
        .prefetch_related(Prefetch("circuits", queryset=circuits_ouverts, to_attr="ouverts"))
    )
    if vue == "regions":
        regions = regions.prefetch_related(None)
    regions = list(regions)
    totaux = {
        "regions": len(regions),
        "circuits": sum(r.nb_circuits for r in regions),
        "paroisses": sum(r.nb_paroisses for r in regions),
    }
    return render(
        request,
        "organisation/territoire.html",
        {"vue": vue, "vues": VUES, "regions": regions, "totaux": totaux},
    )
