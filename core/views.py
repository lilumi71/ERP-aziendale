from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F
from django.shortcuts import render

from .models import Anagrafica, Prodotto


@login_required
def dashboard(request):
    valore_magazzino = Prodotto.objects.aggregate(
        totale=Sum(F("prezzo_unitario") * F("quantita_giacenza"))
    )["totale"] or 0

    context = {
        "n_clienti": Anagrafica.objects.filter(
            tipo__in=[Anagrafica.Tipo.CLIENTE, Anagrafica.Tipo.ENTRAMBI], attivo=True
        ).count(),
        "n_fornitori": Anagrafica.objects.filter(
            tipo__in=[Anagrafica.Tipo.FORNITORE, Anagrafica.Tipo.ENTRAMBI], attivo=True
        ).count(),
        "n_prodotti": Prodotto.objects.filter(attivo=True).count(),
        "valore_magazzino": valore_magazzino,
    }
    return render(request, "core/dashboard.html", context)
