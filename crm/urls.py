from django.urls import path

from . import views

app_name = "crm"

urlpatterns = [
    path("", views.pipeline, name="pipeline"),
    path("direzione/", views.direzione, name="direzione"),
    path("oggi/", views.oggi_view, name="oggi"),
    path("cassa/", views.cassa, name="cassa"),
    path("opportunita/nuova/", views.opportunita_nuova, name="opportunita_nuova"),
    path("opportunita/<int:pk>/", views.opportunita_dettaglio, name="opportunita_dettaglio"),
    path("opportunita/<int:pk>/modifica/", views.opportunita_modifica, name="opportunita_modifica"),
    path("opportunita/<int:pk>/elimina/", views.opportunita_elimina, name="opportunita_elimina"),
    path("opportunita/<int:pk>/fase/", views.opportunita_cambia_fase, name="opportunita_cambia_fase"),
    path("opportunita/<int:pk>/attivita/nuova/", views.attivita_nuova, name="attivita_nuova"),
    path("aziende/", views.AziendaListView.as_view(), name="aziende_lista"),
    path("aziende/nuova/", views.AziendaCreateView.as_view(), name="azienda_nuova"),
    path("aziende/<int:pk>/", views.azienda_dettaglio, name="azienda_dettaglio"),
    path("aziende/<int:pk>/modifica/", views.AziendaUpdateView.as_view(), name="azienda_modifica"),
    path("aziende/<int:pk>/elimina/", views.AziendaDeleteView.as_view(), name="azienda_elimina"),
    path("aziende/<int:pk>/verifica-piva/", views.azienda_verifica_piva, name="azienda_verifica_piva"),
    path("contatti/", views.ContattoListView.as_view(), name="contatti_lista"),
    path("contatti/nuovo/", views.ContattoCreateView.as_view(), name="contatto_nuovo"),
    path("contatti/<int:pk>/modifica/", views.ContattoUpdateView.as_view(), name="contatto_modifica"),
    path("contatti/<int:pk>/elimina/", views.ContattoDeleteView.as_view(), name="contatto_elimina"),
    path("export/opportunita.csv", views.export_opportunita_csv, name="export_opportunita"),
    path("export/attivita.csv", views.export_attivita_csv, name="export_attivita"),
    path("export/aziende.csv", views.export_aziende_csv, name="export_aziende"),
    path("export/contatti.csv", views.export_contatti_csv, name="export_contatti"),
]
