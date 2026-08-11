from django.contrib import admin

from .models import Anagrafica, Prodotto


@admin.register(Anagrafica)
class AnagraficaAdmin(admin.ModelAdmin):
    list_display = ("ragione_sociale", "tipo", "partita_iva", "citta", "attivo")
    list_filter = ("tipo", "attivo")
    search_fields = ("ragione_sociale", "partita_iva", "codice_fiscale")


@admin.register(Prodotto)
class ProdottoAdmin(admin.ModelAdmin):
    list_display = (
        "codice",
        "descrizione",
        "categoria",
        "prezzo_unitario",
        "quantita_giacenza",
        "attivo",
    )
    list_filter = ("categoria", "attivo")
    search_fields = ("codice", "descrizione")
