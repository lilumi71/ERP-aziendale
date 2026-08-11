from django.db import models


class Anagrafica(models.Model):
    """Cliente e/o fornitore dell'azienda."""

    class Tipo(models.TextChoices):
        CLIENTE = "cliente", "Cliente"
        FORNITORE = "fornitore", "Fornitore"
        ENTRAMBI = "entrambi", "Cliente e Fornitore"

    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.CLIENTE)
    ragione_sociale = models.CharField(max_length=255)
    partita_iva = models.CharField("Partita IVA", max_length=20, blank=True)
    codice_fiscale = models.CharField("Codice fiscale", max_length=20, blank=True)
    indirizzo = models.CharField(max_length=255, blank=True)
    citta = models.CharField("Città", max_length=100, blank=True)
    cap = models.CharField("CAP", max_length=10, blank=True)
    provincia = models.CharField(max_length=2, blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    note = models.TextField(blank=True)
    attivo = models.BooleanField(default=True)
    creato_il = models.DateTimeField(auto_now_add=True)
    aggiornato_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Anagrafica"
        verbose_name_plural = "Anagrafiche"
        ordering = ["ragione_sociale"]

    def __str__(self):
        return self.ragione_sociale


class Prodotto(models.Model):
    """Articolo a catalogo/magazzino."""

    codice = models.CharField(max_length=50, unique=True)
    descrizione = models.CharField(max_length=255)
    categoria = models.CharField(max_length=100, blank=True)
    unita_misura = models.CharField("Unità di misura", max_length=10, default="pz")
    prezzo_unitario = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantita_giacenza = models.DecimalField(
        "Quantità in giacenza", max_digits=10, decimal_places=2, default=0
    )
    attivo = models.BooleanField(default=True)
    creato_il = models.DateTimeField(auto_now_add=True)
    aggiornato_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Prodotto"
        verbose_name_plural = "Prodotti"
        ordering = ["codice"]

    def __str__(self):
        return f"{self.codice} - {self.descrizione}"

    @property
    def valore_giacenza(self):
        return self.prezzo_unitario * self.quantita_giacenza
