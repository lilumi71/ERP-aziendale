from django import forms

from .models import Attivita, Azienda, Contatto, Opportunita
from .permissions import is_direttore


class AziendaForm(forms.ModelForm):
    class Meta:
        model = Azienda
        fields = ["ragione_sociale", "piva", "settore", "provincia", "telefono", "email", "linkedin", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}


class ContattoForm(forms.ModelForm):
    class Meta:
        model = Contatto
        fields = ["nome", "ruolo", "azienda", "telefono", "email", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}


class OpportunitaForm(forms.ModelForm):
    class Meta:
        model = Opportunita
        fields = [
            "azienda", "contatto", "commerciale", "fase", "priorita", "tags", "fonte",
            "budget", "ricavo_previsto", "probabilita", "data_chiusura_prevista",
            "condizioni_pagamento",
            "tranche1_pct", "tranche1_giorni", "tranche2_pct", "tranche2_giorni",
            "tranche3_pct", "tranche3_giorni",
            "motivo_perso", "data_prossima_azione", "note",
        ]
        widgets = {
            "data_chiusura_prevista": forms.DateInput(attrs={"type": "date"}),
            "data_prossima_azione": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
            "motivo_perso": forms.TextInput(),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contatto"].required = False
        self.fields["contatto"].queryset = Contatto.objects.select_related("azienda")
        if user is not None and not is_direttore(user):
            self.fields["commerciale"].disabled = True
            self.initial["commerciale"] = user.pk


class AttivitaForm(forms.ModelForm):
    class Meta:
        model = Attivita
        fields = ["tipo", "data", "descrizione"]
        widgets = {
            "data": forms.DateInput(attrs={"type": "date"}),
            "descrizione": forms.Textarea(attrs={"rows": 2, "placeholder": "Cosa è stato fatto..."}),
        }
