from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from . import pricing

UNITA_CHOICES = [
    ("lettera", "Lettera"),
    ("pezzo", "Pezzo"),
    ("ml", "Metro lineare"),
    ("mq", "Metro quadro"),
    ("forfait", "Lavorazione esterna"),
]

UNITA_LISTINO_CHOICES = [
    ("pezzo", "Pezzo"),
    ("ml", "Metro lineare"),
    ("mq", "Metro quadro"),
    ("forfait", "Forfait"),
]


class Listino(models.Model):
    """Contenitore di un listino prezzi (per fornitore, cliente o marchio)."""

    nome = models.CharField(max_length=255)
    azienda = models.ForeignKey(
        "crm.Azienda", null=True, blank=True, on_delete=models.SET_NULL, related_name="listini"
    )
    codice_prefisso = models.CharField(
        "Codice listino (prefisso)", max_length=30, blank=True, help_text="es. ROSSI"
    )
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Listino"
        verbose_name_plural = "Listini"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    def get_absolute_url(self):
        return reverse("preventivi:listino_dettaglio", args=[self.pk])

    def prossimo_codice(self):
        prefix = (self.codice_prefisso or "").strip()
        if not prefix:
            return ""
        massimo = 0
        for articolo in self.articoli.filter(codice__istartswith=f"{prefix}-"):
            suffisso = articolo.codice[len(prefix) + 1 :]
            if suffisso.isdigit():
                massimo = max(massimo, int(suffisso))
        return f"{prefix}-{massimo + 1:03d}"


class ArticoloListino(models.Model):
    listino = models.ForeignKey(Listino, on_delete=models.CASCADE, related_name="articoli")
    codice = models.CharField(max_length=50)
    descrizione = models.CharField(max_length=255)
    unita = models.CharField(max_length=10, choices=UNITA_LISTINO_CHOICES, default="forfait")
    prezzo = models.DecimalField(max_digits=12, decimal_places=2)
    larghezza = models.DecimalField(
        "Larghezza/Lunghezza (mm)", max_digits=10, decimal_places=1, null=True, blank=True
    )
    altezza = models.DecimalField("Altezza (mm)", max_digits=10, decimal_places=1, null=True, blank=True)
    spessore = models.DecimalField("Spessore (mm)", max_digits=6, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "Articolo di listino"
        verbose_name_plural = "Articoli di listino"
        ordering = ["codice"]
        unique_together = [("listino", "codice")]

    def __str__(self):
        return f"{self.codice} — {self.descrizione}"

    @property
    def sviluppo(self):
        """Descrizione breve delle misure sviluppate (mq/ml), se presenti."""
        if not self.larghezza:
            return ""
        if self.unita == "ml":
            ml = self.larghezza / 1000
            return f"{ml:.2f} ml"
        if self.altezza:
            mq = (self.larghezza * self.altezza) / Decimal("1000000")
            return f"{self.larghezza:.0f}×{self.altezza:.0f}mm ({mq:.3f} mq)"
        return ""


class VoceCatalogo(models.Model):
    """Modello di voce ricorrente, per precompilare rapidamente una riga di preventivo."""

    nome = models.CharField(max_length=255)
    unita = models.CharField(max_length=10, choices=UNITA_CHOICES, default="forfait")
    costo_materiale = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_lavorazione = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_taglio_laser = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_taglio_fresa = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_ufficio_tecnico = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_attrezzaggio = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_terzista = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    agente = models.CharField(max_length=150, blank=True)
    provvigione_percentuale = models.DecimalField(max_digits=5, decimal_places=2, default=0, blank=True)

    class Meta:
        verbose_name = "Voce di catalogo"
        verbose_name_plural = "Catalogo voci ricorrenti"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Preventivo(models.Model):
    class Stato(models.TextChoices):
        BOZZA = "bozza", "Bozza"
        INVIATO = "inviato", "Inviato"
        ACCETTATO = "accettato", "Accettato"
        RIFIUTATO = "rifiutato", "Rifiutato"
        SCADUTO = "scaduto", "Scaduto"

    numero = models.CharField("Numero/Nome preventivo", max_length=100)
    numero_base = models.CharField(max_length=100, blank=True, editable=False)
    versione = models.PositiveIntegerField(default=1)
    radice = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="revisioni"
    )

    azienda = models.ForeignKey(
        "crm.Azienda", null=True, blank=True, on_delete=models.SET_NULL, related_name="preventivi"
    )
    opportunita = models.ForeignKey(
        "crm.Opportunita", null=True, blank=True, on_delete=models.SET_NULL, related_name="preventivi"
    )
    cliente = models.CharField("Cliente (ragione sociale)", max_length=255, blank=True)

    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.BOZZA)
    data_accettazione = models.DateField(null=True, blank=True)

    codice_cliente = models.CharField(max_length=50, blank=True)
    partita_iva = models.CharField("Partita IVA", max_length=20, blank=True)
    codice_fiscale = models.CharField("Codice Fiscale", max_length=20, blank=True)
    agente = models.CharField(max_length=150, blank=True)
    data_documento = models.DateField(null=True, blank=True)
    iva_percentuale = models.DecimalField(
        "IVA %", max_digits=5, decimal_places=2, default=Decimal("22")
    )
    indirizzo_cliente = models.TextField("Indirizzo destinatario (Spett.le)", blank=True)
    indirizzo_destinazione = models.TextField(
        "Indirizzo destinazione corrispondenza (se diverso)", blank=True
    )
    banca = models.CharField("Banca di appoggio", max_length=150, blank=True)
    pagamento = models.CharField("Descrizione pagamento", max_length=255, blank=True)
    tempi_consegna = models.CharField(max_length=150, blank=True)
    trasporto = models.CharField("Trasporto a cura di", max_length=150, blank=True)
    note = models.TextField(blank=True)

    creato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="preventivi"
    )
    creato_il = models.DateTimeField(auto_now_add=True)
    aggiornato_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Preventivo"
        verbose_name_plural = "Preventivi"
        ordering = ["-creato_il"]

    def __str__(self):
        suffisso = f" rev.{self.versione}" if self.versione > 1 else ""
        return f"{self.numero}{suffisso}"

    def save(self, *args, **kwargs):
        creazione = self.pk is None
        if not self.numero_base:
            self.numero_base = self.numero
        super().save(*args, **kwargs)
        if creazione and self.radice_id is None:
            self.radice = self
            super().save(update_fields=["radice"])

    def get_absolute_url(self):
        return reverse("preventivi:preventivo_dettaglio", args=[self.pk])

    @property
    def totale(self):
        return self.righe.aggregate(models.Sum("prezzo_finale"))["prezzo_finale__sum"] or Decimal("0")

    def nuova_revisione(self, creato_da=None):
        """Clona il preventivo (e le sue righe) come nuova versione della stessa radice."""
        radice_id = self.radice_id or self.pk
        versione_massima = Preventivo.objects.filter(
            models.Q(radice_id=radice_id) | models.Q(pk=radice_id)
        ).aggregate(models.Max("versione"))["versione__max"] or 1

        campi_da_copiare = [
            "azienda_id", "opportunita_id", "cliente", "codice_cliente", "partita_iva",
            "codice_fiscale", "agente", "iva_percentuale", "indirizzo_cliente",
            "indirizzo_destinazione", "banca", "pagamento", "tempi_consegna", "trasporto", "note",
        ]
        nuovo = Preventivo(
            numero=f"{self.numero_base} rev.{versione_massima + 1}",
            numero_base=self.numero_base,
            versione=versione_massima + 1,
            radice_id=radice_id,
            data_documento=self.data_documento,
            creato_da=creato_da,
            **{campo: getattr(self, campo) for campo in campi_da_copiare},
        )
        nuovo.save()
        for riga in self.righe.all():
            riga.pk = None
            riga.id = None
            riga.preventivo = nuovo
            riga.save()
        return nuovo


class RigaPreventivo(models.Model):
    preventivo = models.ForeignKey(Preventivo, on_delete=models.CASCADE, related_name="righe")
    nome = models.CharField("Descrizione articolo", max_length=255)
    unita = models.CharField(max_length=10, choices=UNITA_CHOICES, default="forfait")
    quantita = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    compilatore = models.CharField("Compilato da", max_length=150, blank=True)
    agente = models.CharField(max_length=150, blank=True)

    costo_materiale = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_lavorazione = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_taglio_laser = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_taglio_fresa = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_ufficio_tecnico = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_attrezzaggio = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    costo_terzista = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)

    margine_target_percentuale = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("38"), validators=[MaxValueValidator(99)]
    )
    buffer_percentuale = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("5"), validators=[MaxValueValidator(99)]
    )
    provvigione_percentuale = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, blank=True, validators=[MaxValueValidator(99)]
    )
    sconto_percentuale = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(99)],
    )

    articolo_listino = models.ForeignKey(
        ArticoloListino, null=True, blank=True, on_delete=models.SET_NULL, related_name="righe_preventivo"
    )

    # Calcolati e salvati al momento del save() — mai fidarsi di un valore
    # calcolato lato client: vengono sempre ricalcolati qui.
    costo_totale = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, editable=False)
    prezzo_finale = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, editable=False)
    margine_residuo_percentuale = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, editable=False
    )
    margine_ok = models.BooleanField(null=True, blank=True, editable=False)

    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Riga di preventivo"
        verbose_name_plural = "Righe di preventivo"
        ordering = ["creato_il"]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        if self.articolo_listino_id:
            self.prezzo_finale = self.articolo_listino.prezzo * self.quantita
            self.costo_totale = None
            self.margine_residuo_percentuale = None
            self.margine_ok = None
        else:
            risultato = pricing.calcola_riga(
                unita=self.unita,
                quantita=self.quantita,
                costi={
                    "materiale": self.costo_materiale,
                    "lavorazione": self.costo_lavorazione,
                    "taglio_laser": self.costo_taglio_laser,
                    "taglio_fresa": self.costo_taglio_fresa,
                    "ufficio_tecnico": self.costo_ufficio_tecnico,
                    "attrezzaggio": self.costo_attrezzaggio,
                    "terzista": self.costo_terzista,
                },
                target_percentuale=self.margine_target_percentuale,
                buffer_percentuale=self.buffer_percentuale,
                provvigione_percentuale=self.provvigione_percentuale,
                sconto_percentuale=self.sconto_percentuale,
            )
            self.costo_totale = risultato.costo_totale
            self.prezzo_finale = risultato.prezzo_finale
            self.margine_residuo_percentuale = risultato.margine_residuo_percentuale
            self.margine_ok = risultato.margine_ok
        super().save(*args, **kwargs)
