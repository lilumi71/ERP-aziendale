from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from .models import ArticoloListino, Listino, Preventivo, RigaPreventivo, VoceCatalogo
from .pricing import calcola_riga

User = get_user_model()


class CalcolaRigaTests(TestCase):
    def test_caso_base_senza_sconto_provvigione_o_buffer(self):
        """target=50%, buffer=0, provv=0, sconto=0 su un costo di 100 → numeri esatti."""
        r = calcola_riga(
            unita="pezzo", quantita=1, costi={"materiale": Decimal("100")},
            target_percentuale=50, buffer_percentuale=0, provvigione_percentuale=0, sconto_percentuale=0,
        )
        self.assertEqual(r.costo_totale, Decimal("100"))
        self.assertEqual(r.prezzo_finale, Decimal("200"))
        self.assertEqual(r.margine_residuo_eur, Decimal("100"))
        self.assertEqual(r.margine_residuo_percentuale, Decimal("50"))
        self.assertTrue(r.margine_ok)

    def test_sconto_alto_erode_il_margine_sotto_target(self):
        r = calcola_riga(
            unita="pezzo", quantita=1, costi={"materiale": Decimal("100")},
            target_percentuale=50, buffer_percentuale=0, provvigione_percentuale=0, sconto_percentuale=50,
        )
        self.assertEqual(r.prezzo_finale, Decimal("100"))
        self.assertEqual(r.margine_residuo_eur, Decimal("0"))
        self.assertEqual(r.margine_residuo_percentuale, Decimal("0"))
        self.assertFalse(r.margine_ok)

    def test_provvigione_non_erode_il_margine_in_euro(self):
        """La provvigione si scarica sul prezzo cliente: il margine in € resta uguale
        rispetto al caso senza provvigione, cambia solo il prezzo finale."""
        senza_provv = calcola_riga(
            unita="pezzo", quantita=1, costi={"materiale": Decimal("100")},
            target_percentuale=38, buffer_percentuale=5, provvigione_percentuale=0, sconto_percentuale=0,
        )
        con_provv = calcola_riga(
            unita="pezzo", quantita=1, costi={"materiale": Decimal("100")},
            target_percentuale=38, buffer_percentuale=5, provvigione_percentuale=10, sconto_percentuale=0,
        )
        self.assertGreater(con_provv.prezzo_finale, senza_provv.prezzo_finale)
        self.assertAlmostEqual(
            float(con_provv.margine_residuo_eur), float(senza_provv.margine_residuo_eur), places=6
        )

    def test_unita_forfait_usa_costo_terzista_e_5_percento_ut_e_logistica(self):
        r = calcola_riga(
            unita="forfait", quantita=1, costi={"terzista": Decimal("1000")},
            target_percentuale=38, buffer_percentuale=5, provvigione_percentuale=0, sconto_percentuale=0,
        )
        # materiale(1000) + ut(50) + log(50) + fissi(100*0.38=38) = 1138
        self.assertEqual(r.costo_totale, Decimal("1138"))

    def test_quantita_moltiplica_il_costo_totale(self):
        r = calcola_riga(
            unita="pezzo", quantita=3, costi={"materiale": Decimal("100")},
            target_percentuale=50, buffer_percentuale=0, provvigione_percentuale=0, sconto_percentuale=0,
        )
        self.assertEqual(r.costo_totale, Decimal("300"))


class RigaPreventivoModelTests(TestCase):
    def setUp(self):
        self.preventivo = Preventivo.objects.create(numero="PRV-TEST-001", cliente="Cliente Test")

    def test_save_calcola_e_persiste_il_prezzo(self):
        riga = RigaPreventivo.objects.create(
            preventivo=self.preventivo, nome="Voce test", unita="pezzo", quantita=1,
            costo_materiale=Decimal("100"), margine_target_percentuale=50, buffer_percentuale=0,
        )
        self.assertEqual(riga.prezzo_finale, Decimal("200"))
        self.assertEqual(riga.costo_totale, Decimal("100"))
        self.assertTrue(riga.margine_ok)

    def test_riga_da_listino_usa_il_prezzo_di_listino(self):
        listino = Listino.objects.create(nome="Listino Test")
        articolo = ArticoloListino.objects.create(
            listino=listino, codice="ART-1", descrizione="Articolo", unita="pezzo", prezzo=Decimal("50")
        )
        riga = RigaPreventivo.objects.create(
            preventivo=self.preventivo, nome="Da listino", unita="pezzo", quantita=3,
            articolo_listino=articolo,
        )
        self.assertEqual(riga.prezzo_finale, Decimal("150"))
        self.assertIsNone(riga.costo_totale)

    def test_radice_e_numero_base_impostati_alla_creazione(self):
        self.assertEqual(self.preventivo.numero_base, "PRV-TEST-001")
        self.assertEqual(self.preventivo.radice_id, self.preventivo.pk)

    def test_nuova_revisione_incrementa_versione_e_copia_le_righe(self):
        RigaPreventivo.objects.create(
            preventivo=self.preventivo, nome="Voce", unita="pezzo", quantita=1, costo_materiale=Decimal("10")
        )
        rev2 = self.preventivo.nuova_revisione()
        self.assertEqual(rev2.versione, 2)
        self.assertEqual(rev2.radice_id, self.preventivo.pk)
        self.assertEqual(rev2.righe.count(), 1)
        self.assertEqual(self.preventivo.righe.count(), 1)  # l'originale non viene toccato


class ViewSmokeTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.utente = User.objects.create_user("luca", password="password123")
        self.client.login(username="luca", password="password123")
        self.preventivo = Preventivo.objects.create(numero="PRV-TEST-002", cliente="Cliente Test")
        RigaPreventivo.objects.create(
            preventivo=self.preventivo, nome="Voce", unita="pezzo", quantita=1, costo_materiale=Decimal("100")
        )
        self.listino = Listino.objects.create(nome="Listino Test")
        ArticoloListino.objects.create(
            listino=self.listino, codice="ART-1", descrizione="Articolo", unita="pezzo", prezzo=Decimal("50")
        )

    def test_lista(self):
        self.assertEqual(self.client.get("/preventivi/").status_code, 200)

    def test_dettaglio(self):
        self.assertEqual(self.client.get(self.preventivo.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get(f"/preventivi/{self.preventivo.pk}/modifica/").status_code, 200)
        riga = self.preventivo.righe.get()
        self.assertEqual(self.client.get(f"/preventivi/righe/{riga.pk}/modifica/").status_code, 200)

    def test_listino_modifica_e_articolo_modifica(self):
        self.assertEqual(self.client.get(f"/preventivi/listini/{self.listino.pk}/modifica/").status_code, 200)
        self.assertEqual(self.client.get("/preventivi/listini/nuovo/").status_code, 200)
        articolo = self.listino.articoli.get()
        self.assertEqual(self.client.get(f"/preventivi/articoli/{articolo.pk}/modifica/").status_code, 200)

    def test_nuovo(self):
        self.assertEqual(self.client.get("/preventivi/nuovo/").status_code, 200)

    def test_listini(self):
        self.assertEqual(self.client.get("/preventivi/listini/").status_code, 200)
        self.assertEqual(self.client.get(self.listino.get_absolute_url()).status_code, 200)

    def test_catalogo(self):
        self.assertEqual(self.client.get("/preventivi/catalogo/").status_code, 200)

    def test_stampa(self):
        self.assertEqual(self.client.get(f"/preventivi/{self.preventivo.pk}/stampa/").status_code, 200)

    def test_export_csv(self):
        self.assertEqual(self.client.get(f"/preventivi/{self.preventivo.pk}/export.csv").status_code, 200)


class FlussiPostTests(TestCase):
    """Percorsi di creazione/modifica via form (POST) end-to-end."""

    def setUp(self):
        self.client = Client()
        self.utente = User.objects.create_user("smoketest", password="password123")
        self.client.login(username="smoketest", password="password123")

    def test_crea_preventivo(self):
        resp = self.client.post(
            "/preventivi/nuovo/",
            {
                "numero": "PRV-SMOKE-1", "cliente": "Prova SRL", "azienda": "", "opportunita": "",
                "codice_cliente": "", "partita_iva": "", "codice_fiscale": "", "agente": "",
                "data_documento": "2026-08-11", "iva_percentuale": "22", "indirizzo_cliente": "",
                "indirizzo_destinazione": "", "banca": "", "pagamento": "", "tempi_consegna": "",
                "trasporto": "", "note": "",
            },
        )
        self.assertEqual(resp.status_code, 302)
        preventivo = Preventivo.objects.get(numero="PRV-SMOKE-1")
        self.assertEqual(preventivo.creato_da, self.utente)

    def test_aggiunge_riga_calcolata(self):
        preventivo = Preventivo.objects.create(numero="PRV-SMOKE-2")
        resp = self.client.post(
            f"/preventivi/{preventivo.pk}/righe/nuova/",
            {
                "nome": "Voce prova", "unita": "pezzo", "quantita": "2", "compilatore": "smoketest",
                "agente": "", "costo_materiale": "50", "costo_lavorazione": "0", "costo_taglio_laser": "0",
                "costo_taglio_fresa": "0", "costo_ufficio_tecnico": "0", "costo_attrezzaggio": "0",
                "costo_terzista": "0", "margine_target_percentuale": "38", "buffer_percentuale": "5",
                "provvigione_percentuale": "10", "sconto_percentuale": "0",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(preventivo.righe.count(), 1)
        riga = preventivo.righe.first()
        self.assertEqual(riga.costo_totale, Decimal("100"))  # 50 mat. * 2 quantità

    def test_cambia_stato_e_nuova_revisione(self):
        preventivo = Preventivo.objects.create(numero="PRV-SMOKE-3")
        resp = self.client.post(f"/preventivi/{preventivo.pk}/stato/", {"stato": "inviato"})
        self.assertEqual(resp.status_code, 302)
        preventivo.refresh_from_db()
        self.assertEqual(preventivo.stato, "inviato")

        resp = self.client.post(f"/preventivi/{preventivo.pk}/nuova-revisione/")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Preventivo.objects.filter(numero_base="PRV-SMOKE-3").count(), 2)

    def test_crea_listino_articolo_e_aggiunge_a_preventivo(self):
        preventivo = Preventivo.objects.create(numero="PRV-SMOKE-4")
        resp = self.client.post("/preventivi/listini/nuovo/", {"nome": "Listino Prova", "azienda": "", "codice_prefisso": "PRV"})
        self.assertEqual(resp.status_code, 302)
        listino = Listino.objects.get(nome="Listino Prova")

        resp = self.client.post(
            f"/preventivi/listini/{listino.pk}/articoli/nuovo/",
            {"codice": "PRV-001", "descrizione": "Articolo prova", "unita": "pezzo", "prezzo": "25",
             "larghezza": "", "altezza": "", "spessore": ""},
        )
        self.assertEqual(resp.status_code, 302)
        articolo = listino.articoli.get(codice="PRV-001")

        resp = self.client.post(
            f"/preventivi/{preventivo.pk}/aggiungi-da-listino/",
            {"articolo": articolo.pk, "quantita": "3", "compilatore": "smoketest"},
        )
        self.assertEqual(resp.status_code, 302)
        riga = preventivo.righe.get()
        self.assertEqual(riga.prezzo_finale, Decimal("75"))
        self.assertIsNone(riga.costo_totale)

    def test_crea_template_catalogo(self):
        resp = self.client.post(
            "/preventivi/catalogo/nuovo/",
            {"nome": "Template prova", "unita": "forfait", "costo_materiale": "0", "costo_lavorazione": "0",
             "costo_taglio_laser": "0", "costo_taglio_fresa": "0", "costo_ufficio_tecnico": "0",
             "costo_attrezzaggio": "0", "costo_terzista": "500", "agente": "Giacomo",
             "provvigione_percentuale": "10"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(VoceCatalogo.objects.filter(nome="Template prova").exists())
