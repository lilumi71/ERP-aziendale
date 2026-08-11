from django.urls import path

from . import views

app_name = "preventivi"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuovo/", views.nuovo, name="nuovo"),
    path("<int:pk>/", views.dettaglio, name="preventivo_dettaglio"),
    path("<int:pk>/modifica/", views.modifica, name="modifica"),
    path("<int:pk>/stato/", views.cambia_stato, name="cambia_stato"),
    path("<int:pk>/nuova-revisione/", views.nuova_revisione, name="nuova_revisione"),
    path("<int:pk>/righe/nuova/", views.riga_nuova, name="riga_nuova"),
    path("righe/<int:pk>/modifica/", views.riga_modifica, name="riga_modifica"),
    path("righe/<int:pk>/elimina/", views.riga_elimina, name="riga_elimina"),
    path("<int:pk>/aggiungi-da-listino/", views.aggiungi_da_listino, name="aggiungi_da_listino"),
    path("<int:pk>/stampa/", views.stampa, name="stampa"),
    path("<int:pk>/export.csv", views.export_csv, name="export_csv"),
    path("listini/", views.listini_lista, name="listini_lista"),
    path("listini/nuovo/", views.listino_nuovo, name="listino_nuovo"),
    path("listini/<int:pk>/", views.listino_dettaglio, name="listino_dettaglio"),
    path("listini/<int:pk>/modifica/", views.listino_modifica, name="listino_modifica"),
    path("listini/<int:pk>/elimina/", views.listino_elimina, name="listino_elimina"),
    path("listini/<int:pk>/articoli/nuovo/", views.articolo_nuovo, name="articolo_nuovo"),
    path("articoli/<int:pk>/modifica/", views.articolo_modifica, name="articolo_modifica"),
    path("articoli/<int:pk>/elimina/", views.articolo_elimina, name="articolo_elimina"),
    path("catalogo/", views.catalogo_lista, name="catalogo_lista"),
    path("catalogo/nuovo/", views.catalogo_nuovo, name="catalogo_nuovo"),
    path("catalogo/<int:pk>/elimina/", views.catalogo_elimina, name="catalogo_elimina"),
]
