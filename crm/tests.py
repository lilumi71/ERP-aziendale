from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase

from .models import Attivita, Azienda, Contatto, Opportunita
from .permissions import DIRETTORE_GROUP_NAME, is_direttore
from .services import tranche_per_opportunita, verifica_piva_formale

User = get_user_model()


class VerificaPivaFormaleTests(TestCase):
    def test_piva_valida(self):
        esito = verifica_piva_formale("01234567897")
        self.assertEqual(esito.esito, "ok")

    def test_piva_con_cifra_di_controllo_sbagliata(self):
        esito = verifica_piva_formale("01234567890")
        self.assertEqual(esito.esito, "ko")

    def test_piva_con_lunghezza_sbagliata(self):
        esito = verifica_piva_formale("123")
        self.assertEqual(esito.esito, "ko")
        self.assertIn("11 cifre", esito.messaggio)

    def test_ignora_caratteri_non_numerici(self):
        esito = verifica_piva_formale("IT 01234567897")
        self.assertEqual(esito.esito, "ok")


class TranchePerOpportunitaTests(TestCase):
    def setUp(self):
        self.azienda = Azienda.objects.create(ragione_sociale="Cliente Test")

    def test_senza_tranche_impostate_usa_100_percento_a_zero_giorni(self):
        opp = Opportunita.objects.create(
            azienda=self.azienda, ricavo_previsto=Decimal("1000"),
            data_chiusura_prevista=date(2026, 1, 1),
        )
        tranche = tranche_per_opportunita(opp)
        self.assertEqual(len(tranche), 1)
        self.assertEqual(tranche[0]["data"], date(2026, 1, 1))
        self.assertEqual(tranche[0]["importo"], Decimal("1000"))

    def test_con_tranche_multiple(self):
        opp = Opportunita.objects.create(
            azienda=self.azienda, ricavo_previsto=Decimal("1000"),
            data_chiusura_prevista=date(2026, 1, 1),
            tranche1_pct=Decimal("30"), tranche1_giorni=0,
            tranche2_pct=Decimal("70"), tranche2_giorni=30,
        )
        tranche = tranche_per_opportunita(opp)
        self.assertEqual(len(tranche), 2)
        self.assertEqual(tranche[0]["importo"], Decimal("300"))
        self.assertEqual(tranche[0]["data"], date(2026, 1, 1))
        self.assertEqual(tranche[1]["importo"], Decimal("700"))
        self.assertEqual(tranche[1]["data"], date(2026, 1, 31))

    def test_senza_ricavo_o_data_restituisce_lista_vuota(self):
        opp = Opportunita.objects.create(azienda=self.azienda)
        self.assertEqual(tranche_per_opportunita(opp), [])


class PermessiTests(TestCase):
    def test_superuser_e_sempre_direttore(self):
        superuser = User.objects.create_superuser("capo", "capo@example.com", "password123")
        self.assertTrue(is_direttore(superuser))

    def test_utente_nel_gruppo_direttore(self):
        gruppo = Group.objects.create(name=DIRETTORE_GROUP_NAME)
        utente = User.objects.create_user("direttrice", password="password123")
        utente.groups.add(gruppo)
        self.assertTrue(is_direttore(utente))

    def test_utente_normale_non_e_direttore(self):
        utente = User.objects.create_user("venditore", password="password123")
        self.assertFalse(is_direttore(utente))


class ScopingOpportunitaTests(TestCase):
    def setUp(self):
        self.azienda = Azienda.objects.create(ragione_sociale="Cliente Test")
        self.commerciale = User.objects.create_user("mario", password="password123")
        self.altro_commerciale = User.objects.create_user("luigi", password="password123")
        self.direttore = User.objects.create_user("capo", password="password123")
        self.direttore.groups.add(Group.objects.create(name=DIRETTORE_GROUP_NAME))
        self.opp_mario = Opportunita.objects.create(azienda=self.azienda, commerciale=self.commerciale)
        self.opp_luigi = Opportunita.objects.create(azienda=self.azienda, commerciale=self.altro_commerciale)

    def test_commerciale_vede_solo_le_proprie(self):
        visibili = Opportunita.objects.visibili_per(self.commerciale)
        self.assertIn(self.opp_mario, visibili)
        self.assertNotIn(self.opp_luigi, visibili)

    def test_direttore_vede_tutto(self):
        visibili = Opportunita.objects.visibili_per(self.direttore)
        self.assertIn(self.opp_mario, visibili)
        self.assertIn(self.opp_luigi, visibili)


class ViewSmokeTests(TestCase):
    """Verifica che le pagine principali del CRM rispondano senza errori di template."""

    def setUp(self):
        self.client = Client()
        self.direttore = User.objects.create_user("direttrice", password="password123")
        self.direttore.groups.add(Group.objects.create(name=DIRETTORE_GROUP_NAME))
        self.client.login(username="direttrice", password="password123")

        self.azienda = Azienda.objects.create(ragione_sociale="Hotel Bellavista", piva="01234567897")
        self.contatto = Contatto.objects.create(nome="Mario Rossi", azienda=self.azienda)
        self.opportunita = Opportunita.objects.create(
            azienda=self.azienda, contatto=self.contatto, commerciale=self.direttore,
            fase=Opportunita.Fase.PROSPECT, ricavo_previsto=Decimal("15000"), probabilita=40,
            data_chiusura_prevista=date.today() + timedelta(days=30),
            data_prossima_azione=date.today() - timedelta(days=1),
        )
        Attivita.objects.create(
            opportunita=self.opportunita, tipo=Attivita.Tipo.CHIAMATA, data=date.today(),
            descrizione="Primo contatto", commerciale=self.direttore,
        )

    def test_pipeline(self):
        self.assertEqual(self.client.get("/crm/").status_code, 200)

    def test_direzione(self):
        self.assertEqual(self.client.get("/crm/direzione/").status_code, 200)

    def test_oggi(self):
        self.assertEqual(self.client.get("/crm/oggi/").status_code, 200)

    def test_cassa(self):
        self.assertEqual(self.client.get("/crm/cassa/").status_code, 200)

    def test_azienda_lista_e_dettaglio(self):
        self.assertEqual(self.client.get("/crm/aziende/").status_code, 200)
        self.assertEqual(self.client.get(self.azienda.get_absolute_url()).status_code, 200)

    def test_contatti_lista(self):
        self.assertEqual(self.client.get("/crm/contatti/").status_code, 200)

    def test_opportunita_dettaglio_e_form(self):
        self.assertEqual(self.client.get(self.opportunita.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get("/crm/opportunita/nuova/").status_code, 200)
        self.assertEqual(
            self.client.get(f"/crm/opportunita/{self.opportunita.pk}/modifica/").status_code, 200
        )
        self.assertEqual(
            self.client.get(f"/crm/opportunita/{self.opportunita.pk}/elimina/").status_code, 200
        )

    def test_azienda_modifica_e_contatto_modifica(self):
        self.assertEqual(self.client.get(f"/crm/aziende/{self.azienda.pk}/modifica/").status_code, 200)
        self.assertEqual(self.client.get("/crm/aziende/nuova/").status_code, 200)
        self.assertEqual(self.client.get(f"/crm/contatti/{self.contatto.pk}/modifica/").status_code, 200)
        self.assertEqual(self.client.get("/crm/contatti/nuovo/").status_code, 200)

    def test_cambia_fase(self):
        resp = self.client.post(f"/crm/opportunita/{self.opportunita.pk}/fase/", {"fase": "trattativa"})
        self.assertEqual(resp.status_code, 200)
        self.opportunita.refresh_from_db()
        self.assertEqual(self.opportunita.fase, "trattativa")

    def test_export_csv(self):
        self.assertEqual(self.client.get("/crm/export/opportunita.csv").status_code, 200)


class FlussiPostTests(TestCase):
    """Percorsi di creazione/modifica via form (POST) end-to-end."""

    def setUp(self):
        self.client = Client()
        self.utente = User.objects.create_user("smoketest", password="password123")
        self.client.login(username="smoketest", password="password123")

    def test_crea_azienda(self):
        resp = self.client.post(
            "/crm/aziende/nuova/",
            {"ragione_sociale": "Prova SRL", "piva": "01234567897", "settore": "Retail",
             "provincia": "PU", "telefono": "", "email": "", "linkedin": "", "note": ""},
        )
        self.assertEqual(resp.status_code, 302)
        azienda = Azienda.objects.get(ragione_sociale="Prova SRL")
        self.assertEqual(azienda.piva, "01234567897")

    def test_crea_contatto(self):
        azienda = Azienda.objects.create(ragione_sociale="Prova SRL")
        resp = self.client.post(
            "/crm/contatti/nuovo/",
            {"nome": "Test Contatto", "ruolo": "CEO", "azienda": azienda.pk,
             "telefono": "", "email": "", "note": ""},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Contatto.objects.filter(nome="Test Contatto", azienda=azienda).exists())

    def test_crea_opportunita_da_form_come_commerciale_non_direttore(self):
        azienda = Azienda.objects.create(ragione_sociale="Prova SRL")
        resp = self.client.post(
            "/crm/opportunita/nuova/",
            {
                "azienda": azienda.pk, "contatto": "", "commerciale": self.utente.pk, "fase": "lead",
                "priorita": 0, "tags": "", "fonte": "", "budget": "", "ricavo_previsto": "5000",
                "probabilita": "20", "data_chiusura_prevista": "", "condizioni_pagamento": "",
                "tranche1_pct": "", "tranche1_giorni": "", "tranche2_pct": "", "tranche2_giorni": "",
                "tranche3_pct": "", "tranche3_giorni": "", "motivo_perso": "",
                "data_prossima_azione": "", "note": "",
            },
        )
        self.assertEqual(resp.status_code, 302)
        opp = Opportunita.objects.get(azienda=azienda)
        # anche se il campo era assente/disabilitato, deve essere assegnata all'utente loggato
        self.assertEqual(opp.commerciale, self.utente)
        self.assertEqual(opp.ricavo_previsto, Decimal("5000"))

    def test_registra_attivita(self):
        azienda = Azienda.objects.create(ragione_sociale="Prova SRL")
        opp = Opportunita.objects.create(azienda=azienda, commerciale=self.utente)
        resp = self.client.post(
            f"/crm/opportunita/{opp.pk}/attivita/nuova/",
            {"tipo": "Chiamata", "data": "2026-08-11", "descrizione": "test"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(opp.attivita.count(), 1)

    def test_verifica_piva_formale(self):
        azienda = Azienda.objects.create(ragione_sociale="Prova SRL", piva="01234567897")
        resp = self.client.post(f"/crm/aziende/{azienda.pk}/verifica-piva/", {"azione": "formale"})
        self.assertEqual(resp.status_code, 302)
        azienda.refresh_from_db()
        self.assertEqual(azienda.piva_stato, Azienda.StatoPiva.VALIDA)
