from django import forms
from django.contrib.auth.forms import AuthenticationForm

from apps.comptes.models import normaliser_identifiant


class FormulaireConnexion(AuthenticationForm):
    username = forms.CharField(
        label="Identifiant (matricule)",
        max_length=40,
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocapitalize": "characters",
                "autocomplete": "username",
                "spellcheck": "false",
                # Saisie simplifiée (16/12/2026) : tirets et « AS » ajoutés pendant la frappe
                # (site.js::formatMatricule) ; un identifiant technique reste libre.
                "data-format": "matricule",
                "placeholder": "2015-01AS-0157",
                # « Entrée » mène au mot de passe (16/12/2026, site.js : data-entree).
                "data-entree": "suivant",
                "enterkeyhint": "next",
            }
        ),
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "enterkeyhint": "go"}
        ),
    )
    error_messages = {
        "invalid_login": "Identifiant ou mot de passe incorrect.",
        "inactive": "Ce compte est désactivé.",
    }

    def clean_username(self):
        return normaliser_identifiant(self.cleaned_data["username"])
