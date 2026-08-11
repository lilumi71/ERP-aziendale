from django.contrib import admin

from .models import ArticoloListino, Listino, Preventivo, RigaPreventivo, VoceCatalogo


class ArticoloListinoInline(admin.TabularInline):
    model = ArticoloListino
    extra = 0


@admin.register(Listino)
class ListinoAdmin(admin.ModelAdmin):
    list_display = ("nome", "azienda", "codice_prefisso")
    search_fields = ("nome", "azienda__ragione_sociale")
    inlines = [ArticoloListinoInline]


@admin.register(VoceCatalogo)
class VoceCatalogoAdmin(admin.ModelAdmin):
    list_display = ("nome", "unita", "agente")
    search_fields = ("nome",)


class RigaPreventivoInline(admin.TabularInline):
    model = RigaPreventivo
    extra = 0
    readonly_fields = ("costo_totale", "prezzo_finale", "margine_residuo_percentuale")


@admin.register(Preventivo)
class PreventivoAdmin(admin.ModelAdmin):
    list_display = ("numero", "versione", "cliente", "stato", "data_documento", "totale")
    list_filter = ("stato",)
    search_fields = ("numero", "cliente", "azienda__ragione_sociale")
    autocomplete_fields = ("azienda", "opportunita")
    inlines = [RigaPreventivoInline]
