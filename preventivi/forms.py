from django import forms

from .models import ArticoloListino, Listino, Preventivo, RigaPreventivo, VoceCatalogo


class PreventivoForm(forms.ModelForm):
    class Meta:
        model = Preventivo
        fields = [
            "numero", "cliente", "azienda", "opportunita", "codice_cliente", "partita_iva",
            "codice_fiscale", "agente", "data_documento", "iva_percentuale", "indirizzo_cliente",
            "indirizzo_destinazione", "banca", "pagamento", "tempi_consegna", "trasporto", "note",
        ]
        widgets = {
            "data_documento": forms.DateInput(attrs={"type": "date"}),
            "indirizzo_cliente": forms.Textarea(attrs={"rows": 3}),
            "indirizzo_destinazione": forms.Textarea(attrs={"rows": 3}),
            "note": forms.Textarea(attrs={"rows": 2}),
        }


class RigaPreventivoForm(forms.ModelForm):
    class Meta:
        model = RigaPreventivo
        fields = [
            "nome", "unita", "quantita", "compilatore", "agente",
            "costo_materiale", "costo_lavorazione", "costo_taglio_laser", "costo_taglio_fresa",
            "costo_ufficio_tecnico", "costo_attrezzaggio", "costo_terzista",
            "margine_target_percentuale", "buffer_percentuale", "provvigione_percentuale",
            "sconto_percentuale",
        ]


class ListinoForm(forms.ModelForm):
    class Meta:
        model = Listino
        fields = ["nome", "azienda", "codice_prefisso"]


class ArticoloListinoForm(forms.ModelForm):
    class Meta:
        model = ArticoloListino
        fields = ["codice", "descrizione", "unita", "prezzo", "larghezza", "altezza", "spessore"]


class ArticoloAggiungiAPreventivoForm(forms.Form):
    quantita = forms.DecimalField(max_digits=12, decimal_places=3, initial=1, min_value=0)
    compilatore = forms.CharField(max_length=150)


class VoceCatalogoForm(forms.ModelForm):
    class Meta:
        model = VoceCatalogo
        fields = [
            "nome", "unita", "costo_materiale", "costo_lavorazione", "costo_taglio_laser",
            "costo_taglio_fresa", "costo_ufficio_tecnico", "costo_attrezzaggio", "costo_terzista",
            "agente", "provvigione_percentuale",
        ]
