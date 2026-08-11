from django.contrib import admin

from .models import Attivita, Azienda, Contatto, Opportunita


@admin.register(Azienda)
class AziendaAdmin(admin.ModelAdmin):
    list_display = ("ragione_sociale", "piva", "piva_stato", "settore", "provincia")
    list_filter = ("piva_stato", "settore")
    search_fields = ("ragione_sociale", "piva")


@admin.register(Contatto)
class ContattoAdmin(admin.ModelAdmin):
    list_display = ("nome", "ruolo", "azienda", "telefono", "email")
    list_filter = ("azienda",)
    search_fields = ("nome", "azienda__ragione_sociale")


@admin.register(Opportunita)
class OpportunitaAdmin(admin.ModelAdmin):
    list_display = (
        "azienda",
        "fase",
        "commerciale",
        "ricavo_previsto",
        "probabilita",
        "data_chiusura_prevista",
        "priorita",
    )
    list_filter = ("fase", "commerciale", "fonte")
    search_fields = ("azienda__ragione_sociale", "contatto__nome", "tags")
    autocomplete_fields = ("azienda", "contatto")


@admin.register(Attivita)
class AttivitaAdmin(admin.ModelAdmin):
    list_display = ("opportunita", "tipo", "data", "commerciale")
    list_filter = ("tipo",)
    search_fields = ("opportunita__azienda__ragione_sociale", "descrizione")
