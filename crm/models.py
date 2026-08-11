from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse


class Azienda(models.Model):
    """Azienda del CRM (prospect/cliente), distinta dall'Anagrafica contabile di core."""

    class StatoPiva(models.TextChoices):
        NON_CONTROLLATA = "non_controllata", "Da controllare"
        VALIDA = "valida", "Formalmente valida"
        NON_VALIDA = "non_valida", "Non valida"
        VERIFICATA_MANUALE = "verificata_manuale", "Verificata (VIES)"

    class Settore(models.TextChoices):
        HOSPITALITY = "Hospitality", "Hospitality"
        RETAIL = "Retail", "Retail"
        INDUSTRY = "Industry", "Industry"

    ragione_sociale = models.CharField(max_length=255)
    piva = models.CharField("Partita IVA", max_length=20, blank=True)
    piva_stato = models.CharField(
        "Stato P.IVA", max_length=20, choices=StatoPiva.choices, default=StatoPiva.NON_CONTROLLATA
    )
    piva_verificata_il = models.DateField("P.IVA verificata il", null=True, blank=True)
    settore = models.CharField(max_length=20, choices=Settore.choices, blank=True)
    provincia = models.CharField("Provincia/Zona", max_length=100, blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    linkedin = models.CharField("LinkedIn", max_length=255, blank=True)
    note = models.TextField(blank=True)
    creato_il = models.DateTimeField(auto_now_add=True)
    aggiornato_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Azienda"
        verbose_name_plural = "Aziende"
        ordering = ["ragione_sociale"]

    def __str__(self):
        return self.ragione_sociale

    def get_absolute_url(self):
        return reverse("crm:azienda_dettaglio", args=[self.pk])


class Contatto(models.Model):
    """Persona di riferimento presso un'azienda."""

    nome = models.CharField(max_length=255)
    ruolo = models.CharField(max_length=150, blank=True)
    azienda = models.ForeignKey(
        Azienda, null=True, blank=True, on_delete=models.SET_NULL, related_name="contatti"
    )
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    note = models.TextField(blank=True)
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Contatto"
        verbose_name_plural = "Contatti"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class OpportunitaQuerySet(models.QuerySet):
    def visibili_per(self, user):
        from .permissions import is_direttore

        if is_direttore(user):
            return self
        return self.filter(commerciale=user)

    def aperte(self):
        return self.exclude(fase=Opportunita.Fase.PERSO)


class Opportunita(models.Model):
    """Voce di pipeline commerciale (lead → prospect → trattativa → cliente/perso)."""

    class Fase(models.TextChoices):
        LEAD = "lead", "Lead"
        PROSPECT = "prospect", "Prospect qualificato"
        TRATTATIVA = "trattativa", "Trattativa"
        CLIENTE = "cliente", "Cliente"
        PERSO = "perso", "Perso"

    class Fonte(models.TextChoices):
        FIERA = "Fiera", "Fiera"
        SITO_WEB = "Sito web", "Sito web"
        PASSAPAROLA = "Passaparola", "Passaparola"
        RICERCA_DM = "Ricerca decision maker", "Ricerca decision maker"
        SEGNALAZIONE = "Segnalazione", "Segnalazione"
        ALTRO = "Altro", "Altro"

    azienda = models.ForeignKey(Azienda, on_delete=models.CASCADE, related_name="opportunita")
    contatto = models.ForeignKey(
        Contatto, null=True, blank=True, on_delete=models.SET_NULL, related_name="opportunita"
    )
    commerciale = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="opportunita",
        verbose_name="Commerciale assegnato",
    )
    fase = models.CharField(max_length=20, choices=Fase.choices, default=Fase.LEAD)
    priorita = models.PositiveSmallIntegerField(
        default=0, choices=[(0, "—"), (1, "★"), (2, "★★"), (3, "★★★")]
    )
    tags = models.CharField(max_length=255, blank=True, help_text="Separati da virgola")
    fonte = models.CharField(max_length=30, choices=Fonte.choices, blank=True)
    budget = models.DecimalField("Budget cliente (€)", max_digits=12, decimal_places=2, null=True, blank=True)
    ricavo_previsto = models.DecimalField(
        "Ricavo previsto (€)", max_digits=12, decimal_places=2, null=True, blank=True
    )
    probabilita = models.PositiveSmallIntegerField(
        "Probabilità (%)",
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    data_chiusura_prevista = models.DateField(null=True, blank=True)
    condizioni_pagamento = models.CharField(max_length=255, blank=True)

    tranche1_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    tranche1_giorni = models.IntegerField(null=True, blank=True)
    tranche2_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    tranche2_giorni = models.IntegerField(null=True, blank=True)
    tranche3_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    tranche3_giorni = models.IntegerField(null=True, blank=True)

    motivo_perso = models.CharField(max_length=255, blank=True)
    data_prossima_azione = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True)

    creato_il = models.DateTimeField(auto_now_add=True)
    aggiornato_il = models.DateTimeField(auto_now=True)

    objects = OpportunitaQuerySet.as_manager()

    class Meta:
        verbose_name = "Opportunità"
        verbose_name_plural = "Opportunità"
        ordering = ["-priorita", "-creato_il"]

    def __str__(self):
        return f"{self.azienda.ragione_sociale} — {self.get_fase_display()}"

    def get_absolute_url(self):
        return reverse("crm:opportunita_dettaglio", args=[self.pk])

    @property
    def scaduta(self):
        from datetime import date

        return bool(self.data_prossima_azione and self.data_prossima_azione < date.today())


class Attivita(models.Model):
    """Interazione registrata su un'opportunità (chiamata, email, incontro, nota...)."""

    class Tipo(models.TextChoices):
        CHIAMATA = "Chiamata", "Chiamata"
        EMAIL = "Email", "Email"
        INCONTRO = "Incontro/Visita", "Incontro/Visita"
        INVIO_PREVENTIVO = "Invio preventivo", "Invio preventivo"
        NOTA = "Nota", "Nota"
        ALTRO = "Altro", "Altro"

    opportunita = models.ForeignKey(Opportunita, on_delete=models.CASCADE, related_name="attivita")
    tipo = models.CharField(max_length=30, choices=Tipo.choices, default=Tipo.NOTA)
    data = models.DateField()
    descrizione = models.TextField(blank=True)
    commerciale = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="attivita"
    )
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Attività"
        verbose_name_plural = "Attività"
        ordering = ["-data", "-creato_il"]

    def __str__(self):
        return f"{self.tipo} — {self.opportunita} ({self.data})"
