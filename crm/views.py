import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AttivitaForm, AziendaForm, ContattoForm, OpportunitaForm
from .models import Attivita, Azienda, Contatto, Opportunita
from .permissions import is_direttore
from .services import (
    etichetta_mese,
    opportunita_ferma,
    tranche_per_opportunita,
    valore_ponderato_opportunita,
    verifica_piva_formale,
)

User = get_user_model()


def direttore_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_direttore(request.user):
            return HttpResponseForbidden("Questa sezione è riservata alla Direzione.")
        return view_func(request, *args, **kwargs)

    return wrapper


# ---------------------------------------------------------------- Pipeline

@login_required
def pipeline(request):
    qs = Opportunita.objects.visibili_per(request.user).select_related("azienda", "contatto", "commerciale")

    termine = request.GET.get("q", "").strip()
    if termine:
        qs = qs.filter(
            Q(azienda__ragione_sociale__icontains=termine)
            | Q(contatto__nome__icontains=termine)
            | Q(tags__icontains=termine)
        )

    direttore = is_direttore(request.user)
    commerciale_filtro = request.GET.get("commerciale", "") if direttore else ""
    if commerciale_filtro:
        qs = qs.filter(commerciale_id=commerciale_filtro)

    elementi = list(qs)
    colonne = [
        {
            "valore": valore,
            "etichetta": etichetta,
            "elementi": [o for o in elementi if o.fase == valore],
        }
        for valore, etichetta in Opportunita.Fase.choices
    ]
    for colonna in colonne:
        colonna["totale"] = sum((o.ricavo_previsto or Decimal("0")) for o in colonna["elementi"])

    aperte = [o for o in elementi if o.fase not in (Opportunita.Fase.PERSO, Opportunita.Fase.CLIENTE)]
    vinte = [o for o in elementi if o.fase == Opportunita.Fase.CLIENTE]
    perse = [o for o in elementi if o.fase == Opportunita.Fase.PERSO]

    commerciali = (
        User.objects.filter(opportunita__isnull=False).distinct().order_by("username") if direttore else []
    )

    return render(
        request,
        "crm/pipeline.html",
        {
            "colonne": colonne,
            "termine": termine,
            "commerciale_filtro": commerciale_filtro,
            "commerciali": commerciali,
            "is_direttore": direttore,
            "n_totali": len(elementi),
            "n_aperte": len(aperte),
            "valore_pipeline": sum((o.ricavo_previsto or Decimal("0")) for o in aperte),
            "valore_ponderato": sum(valore_ponderato_opportunita(o) for o in aperte),
            "n_vinte": len(vinte),
            "valore_vinte": sum((o.ricavo_previsto or Decimal("0")) for o in vinte),
            "n_perse": len(perse),
            "valore_perse": sum((o.ricavo_previsto or Decimal("0")) for o in perse),
        },
    )


@login_required
def opportunita_nuova(request):
    azienda_id = request.GET.get("azienda")
    istanza = Opportunita(azienda_id=azienda_id) if azienda_id else Opportunita()
    if request.method == "POST":
        form = OpportunitaForm(request.POST, instance=istanza, user=request.user)
        if form.is_valid():
            opp = form.save(commit=False)
            if not is_direttore(request.user):
                opp.commerciale = request.user
            opp.save()
            messages.success(request, "Opportunità creata.")
            return redirect(opp.get_absolute_url())
    else:
        form = OpportunitaForm(instance=istanza, user=request.user)
    return render(request, "crm/opportunita_form.html", {"form": form, "nuova": True})


@login_required
def opportunita_dettaglio(request, pk):
    opp = get_object_or_404(
        Opportunita.objects.visibili_per(request.user).select_related("azienda", "contatto", "commerciale"),
        pk=pk,
    )
    form_attivita = AttivitaForm(initial={"data": date.today()})
    return render(
        request,
        "crm/opportunita_dettaglio.html",
        {
            "opportunita": opp,
            "attivita": opp.attivita.all(),
            "form_attivita": form_attivita,
            "tranche": tranche_per_opportunita(opp),
        },
    )


@login_required
def opportunita_modifica(request, pk):
    opp = get_object_or_404(Opportunita.objects.visibili_per(request.user), pk=pk)
    if request.method == "POST":
        form = OpportunitaForm(request.POST, instance=opp, user=request.user)
        if form.is_valid():
            aggiornata = form.save(commit=False)
            if not is_direttore(request.user):
                aggiornata.commerciale = request.user
            aggiornata.save()
            messages.success(request, "Opportunità aggiornata.")
            return redirect(aggiornata.get_absolute_url())
    else:
        form = OpportunitaForm(instance=opp, user=request.user)
    return render(request, "crm/opportunita_form.html", {"form": form, "nuova": False, "opportunita": opp})


@login_required
def opportunita_elimina(request, pk):
    opp = get_object_or_404(Opportunita.objects.visibili_per(request.user), pk=pk)
    if request.method == "POST":
        opp.delete()
        messages.success(request, "Opportunità eliminata.")
        return redirect("crm:pipeline")
    return render(request, "crm/conferma_elimina.html", {"oggetto": opp, "tipo": "l'opportunità"})


@login_required
def opportunita_cambia_fase(request, pk):
    """Endpoint JSON usato dal drag&drop del kanban (fallback: form di modifica)."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    opp = get_object_or_404(Opportunita.objects.visibili_per(request.user), pk=pk)
    nuova_fase = request.POST.get("fase")
    if nuova_fase not in Opportunita.Fase.values:
        return JsonResponse({"ok": False, "errore": "Fase non valida."}, status=400)
    opp.fase = nuova_fase
    if nuova_fase == Opportunita.Fase.PERSO and request.POST.get("motivo_perso"):
        opp.motivo_perso = request.POST["motivo_perso"]
    opp.save()
    return JsonResponse({"ok": True, "fase": opp.fase})


@login_required
def attivita_nuova(request, pk):
    opp = get_object_or_404(Opportunita.objects.visibili_per(request.user), pk=pk)
    if request.method == "POST":
        form = AttivitaForm(request.POST)
        if form.is_valid():
            attivita = form.save(commit=False)
            attivita.opportunita = opp
            attivita.commerciale = opp.commerciale
            attivita.save()
            messages.success(request, "Attività registrata.")
        else:
            messages.error(request, "Controlla i dati dell'attività.")
    return redirect("crm:opportunita_dettaglio", pk=pk)


# ------------------------------------------------------------------ Aziende

class AziendaListView(LoginRequiredMixin, ListView):
    model = Azienda
    template_name = "crm/azienda_lista.html"
    context_object_name = "aziende"
    paginate_by = 50

    def get_queryset(self):
        qs = Azienda.objects.all()
        termine = self.request.GET.get("q", "").strip()
        if termine:
            qs = qs.filter(Q(ragione_sociale__icontains=termine) | Q(piva__icontains=termine))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["termine"] = self.request.GET.get("q", "")
        return ctx


class AziendaCreateView(LoginRequiredMixin, CreateView):
    model = Azienda
    form_class = AziendaForm
    template_name = "crm/azienda_form.html"


class AziendaUpdateView(LoginRequiredMixin, UpdateView):
    model = Azienda
    form_class = AziendaForm
    template_name = "crm/azienda_form.html"


class AziendaDeleteView(LoginRequiredMixin, DeleteView):
    model = Azienda
    template_name = "crm/conferma_elimina.html"
    success_url = reverse_lazy("crm:aziende_lista")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["tipo"] = "l'azienda"
        ctx["oggetto"] = self.object
        return ctx


@login_required
def azienda_dettaglio(request, pk):
    azienda = get_object_or_404(Azienda, pk=pk)
    return render(
        request,
        "crm/azienda_dettaglio.html",
        {
            "azienda": azienda,
            "opportunita": azienda.opportunita.visibili_per(request.user).select_related("commerciale"),
            "contatti": azienda.contatti.all(),
            "attivita": Attivita.objects.filter(opportunita__azienda=azienda)
            .select_related("opportunita")
            .order_by("-data")[:30],
        },
    )


@login_required
def azienda_verifica_piva(request, pk):
    azienda = get_object_or_404(Azienda, pk=pk)
    if request.method == "POST":
        if request.POST.get("azione") == "manuale":
            azienda.piva_stato = Azienda.StatoPiva.VERIFICATA_MANUALE
            azienda.piva_verificata_il = date.today()
            messages.success(request, "P.IVA segnata come verificata manualmente.")
        else:
            esito = verifica_piva_formale(azienda.piva)
            azienda.piva_stato = (
                Azienda.StatoPiva.VALIDA if esito.esito == "ok" else Azienda.StatoPiva.NON_VALIDA
            )
            messages.info(request, esito.messaggio)
        azienda.save()
    return redirect("crm:azienda_dettaglio", pk=pk)


# ----------------------------------------------------------------- Contatti

class ContattoListView(LoginRequiredMixin, ListView):
    model = Contatto
    template_name = "crm/contatto_lista.html"
    context_object_name = "contatti"
    paginate_by = 50

    def get_queryset(self):
        qs = Contatto.objects.select_related("azienda")
        termine = self.request.GET.get("q", "").strip()
        if termine:
            qs = qs.filter(Q(nome__icontains=termine) | Q(azienda__ragione_sociale__icontains=termine))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["termine"] = self.request.GET.get("q", "")
        return ctx


class ContattoCreateView(LoginRequiredMixin, CreateView):
    model = Contatto
    form_class = ContattoForm
    template_name = "crm/contatto_form.html"
    success_url = reverse_lazy("crm:contatti_lista")


class ContattoUpdateView(LoginRequiredMixin, UpdateView):
    model = Contatto
    form_class = ContattoForm
    template_name = "crm/contatto_form.html"
    success_url = reverse_lazy("crm:contatti_lista")


class ContattoDeleteView(LoginRequiredMixin, DeleteView):
    model = Contatto
    template_name = "crm/conferma_elimina.html"
    success_url = reverse_lazy("crm:contatti_lista")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["tipo"] = "il contatto"
        ctx["oggetto"] = self.object
        return ctx


# --------------------------------------------------------- Direzione/Oggi/Cassa

@direttore_required
def direzione(request):
    oggi = date.today()
    commerciali = User.objects.filter(opportunita__isnull=False).distinct().order_by("username")
    righe = []
    for utente in commerciali:
        opportunita_utente = Opportunita.objects.filter(commerciale=utente).select_related("azienda")
        aperte = [
            o for o in opportunita_utente if o.fase not in (Opportunita.Fase.PERSO, Opportunita.Fase.CLIENTE)
        ]
        vinte = sum(1 for o in opportunita_utente if o.fase == Opportunita.Fase.CLIENTE)
        perse = sum(1 for o in opportunita_utente if o.fase == Opportunita.Fase.PERSO)
        righe.append(
            {
                "utente": utente,
                "n_aperte": len(aperte),
                "valore_pipeline": sum((o.ricavo_previsto or Decimal("0")) for o in aperte),
                "valore_ponderato": sum(valore_ponderato_opportunita(o) for o in aperte),
                "vinte": vinte,
                "perse": perse,
                "win_rate": round(vinte / (vinte + perse) * 100) if (vinte + perse) > 0 else None,
                "scadute": sum(1 for o in aperte if o.data_prossima_azione and o.data_prossima_azione < oggi),
                "ferme": sum(1 for o in aperte if opportunita_ferma(o)),
                "attivita_recenti": Attivita.objects.filter(
                    commerciale=utente, data__gte=oggi - timedelta(days=30)
                ).count(),
            }
        )
    return render(
        request,
        "crm/direzione.html",
        {"righe": righe, "non_assegnate": Opportunita.objects.filter(commerciale__isnull=True).count()},
    )


@login_required
def oggi_view(request):
    oggi = date.today()
    aperti = list(
        Opportunita.objects.visibili_per(request.user)
        .exclude(fase__in=[Opportunita.Fase.PERSO, Opportunita.Fase.CLIENTE])
        .select_related("azienda", "contatto")
    )
    scadute = sorted(
        (o for o in aperti if o.data_prossima_azione and o.data_prossima_azione < oggi),
        key=lambda o: o.data_prossima_azione,
    )
    da_oggi = [o for o in aperti if o.data_prossima_azione == oggi]
    gia_elencate = set(o.pk for o in scadute) | set(o.pk for o in da_oggi)
    ferme = [o for o in aperti if o.pk not in gia_elencate and opportunita_ferma(o)]
    return render(request, "crm/oggi.html", {"scadute": scadute, "oggi_list": da_oggi, "ferme": ferme})


@login_required
def cassa(request):
    aperte = list(
        Opportunita.objects.visibili_per(request.user)
        .exclude(fase=Opportunita.Fase.PERSO)
        .select_related("azienda")
    )

    gruppi = defaultdict(list)
    for o in aperte:
        chiave = o.data_chiusura_prevista.strftime("%Y-%m") if o.data_chiusura_prevista else "senza-data"
        gruppi[chiave].append(o)
    chiavi_ordinate = sorted(k for k in gruppi if k != "senza-data")
    if "senza-data" in gruppi:
        chiavi_ordinate.append("senza-data")
    righe_contrattuali = [
        {
            "mese": etichetta_mese(chiave),
            "n": len(gruppi[chiave]),
            "valore": sum((o.ricavo_previsto or Decimal("0")) for o in gruppi[chiave]),
            "ponderato": sum(valore_ponderato_opportunita(o) for o in gruppi[chiave]),
        }
        for chiave in chiavi_ordinate
    ]

    incassi = defaultdict(lambda: Decimal("0"))
    senza_piano = 0
    for o in aperte:
        tranche = tranche_per_opportunita(o)
        if not tranche:
            if o.ricavo_previsto and not o.data_chiusura_prevista:
                senza_piano += 1
            continue
        for t in tranche:
            incassi[t["data"].strftime("%Y-%m")] += t["importo"]
    righe_incassi = [{"mese": etichetta_mese(k), "importo": incassi[k]} for k in sorted(incassi)]

    return render(
        request,
        "crm/cassa.html",
        {"righe_contrattuali": righe_contrattuali, "righe_incassi": righe_incassi, "senza_piano": senza_piano},
    )


# ---------------------------------------------------------------------- CSV

def _csv_response(nomefile, intestazioni, righe):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{nomefile}"'
    writer = csv.writer(response)
    writer.writerow(intestazioni)
    writer.writerows(righe)
    return response


@login_required
def export_opportunita_csv(request):
    qs = Opportunita.objects.visibili_per(request.user).select_related("azienda", "contatto", "commerciale")
    righe = [
        [
            o.azienda.ragione_sociale, o.contatto.nome if o.contatto else "", o.get_fase_display(),
            o.commerciale.get_username() if o.commerciale else "", o.priorita, o.tags, o.fonte,
            o.budget or "", o.ricavo_previsto or "", o.probabilita or "",
            o.data_chiusura_prevista or "", o.condizioni_pagamento,
            o.motivo_perso, o.data_prossima_azione or "", o.note,
        ]
        for o in qs
    ]
    return _csv_response(
        "pipeline-giromari.csv",
        ["azienda", "contatto", "fase", "commerciale", "priorita", "tags", "fonte", "budget",
         "ricavo_previsto", "probabilita", "data_chiusura_prevista", "condizioni_pagamento",
         "motivo_perso", "data_prossima_azione", "note"],
        righe,
    )


@login_required
def export_attivita_csv(request):
    qs = Attivita.objects.filter(opportunita__in=Opportunita.objects.visibili_per(request.user)).select_related(
        "opportunita__azienda", "commerciale"
    )
    righe = [
        [a.data, a.tipo, a.opportunita.azienda.ragione_sociale, a.descrizione,
         a.commerciale.get_username() if a.commerciale else ""]
        for a in qs
    ]
    return _csv_response("attivita-giromari.csv", ["data", "tipo", "azienda", "descrizione", "commerciale"], righe)


@login_required
def export_aziende_csv(request):
    righe = [
        [a.ragione_sociale, a.piva, a.piva_stato, a.piva_verificata_il or "", a.settore, a.provincia,
         a.telefono, a.email, a.linkedin, a.note]
        for a in Azienda.objects.all()
    ]
    return _csv_response(
        "anagrafica-aziende-giromari.csv",
        ["ragione_sociale", "piva", "piva_stato", "piva_verificata_il", "settore", "provincia",
         "telefono", "email", "linkedin", "note"],
        righe,
    )


@login_required
def export_contatti_csv(request):
    righe = [
        [c.nome, c.ruolo, c.azienda.ragione_sociale if c.azienda else "", c.telefono, c.email, c.note]
        for c in Contatto.objects.select_related("azienda").all()
    ]
    return _csv_response(
        "anagrafica-contatti-giromari.csv", ["nome", "ruolo", "azienda", "telefono", "email", "note"], righe
    )
