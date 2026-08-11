import csv
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from crm.models import Azienda, Opportunita

from .forms import ArticoloListinoForm, ListinoForm, PreventivoForm, RigaPreventivoForm, VoceCatalogoForm
from .models import ArticoloListino, Listino, Preventivo, RigaPreventivo, VoceCatalogo

UNITA_ABBREV = {"pezzo": "PZ", "ml": "ML", "mq": "MQ", "lettera": "LET", "forfait": "A CORPO"}


def _csv_response(nomefile, intestazioni, righe):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{nomefile}"'
    writer = csv.writer(response)
    writer.writerow(intestazioni)
    writer.writerows(righe)
    return response


# ------------------------------------------------------------------- Preventivi

@login_required
def lista(request):
    qs = Preventivo.objects.select_related("azienda", "opportunita")
    stato = request.GET.get("stato", "")
    termine = request.GET.get("q", "").strip()
    if stato:
        qs = qs.filter(stato=stato)
    if termine:
        qs = qs.filter(Q(numero__icontains=termine) | Q(cliente__icontains=termine))
    return render(
        request,
        "preventivi/lista.html",
        {"preventivi": qs, "stato": stato, "termine": termine, "stati": Preventivo.Stato.choices},
    )


@login_required
def nuovo(request):
    opportunita = azienda = None
    opportunita_id = request.GET.get("opportunita") or request.POST.get("opportunita")
    azienda_id = request.GET.get("azienda") or request.POST.get("azienda")
    if opportunita_id:
        opportunita = Opportunita.objects.filter(pk=opportunita_id).select_related("azienda").first()
        azienda = opportunita.azienda if opportunita else None
    elif azienda_id:
        azienda = Azienda.objects.filter(pk=azienda_id).first()

    if request.method == "POST":
        form = PreventivoForm(request.POST)
        if form.is_valid():
            preventivo = form.save(commit=False)
            preventivo.creato_da = request.user
            preventivo.save()
            messages.success(request, "Preventivo creato.")
            return redirect(preventivo.get_absolute_url())
    else:
        initial = {"data_documento": date.today()}
        if azienda:
            initial.update(
                {"azienda": azienda.pk, "cliente": azienda.ragione_sociale,
                 "partita_iva": azienda.piva, "codice_fiscale": azienda.piva}
            )
        if opportunita:
            initial["opportunita"] = opportunita.pk
        form = PreventivoForm(initial=initial)
    return render(request, "preventivi/preventivo_form.html", {"form": form, "nuovo": True})


@login_required
def dettaglio(request, pk):
    preventivo = get_object_or_404(Preventivo.objects.select_related("azienda", "opportunita"), pk=pk)
    radice_id = preventivo.radice_id or preventivo.pk
    catalogo = VoceCatalogo.objects.all()
    catalogo_valori = {
        str(t.pk): {
            "unita": t.unita,
            "costo_materiale": t.costo_materiale, "costo_lavorazione": t.costo_lavorazione,
            "costo_taglio_laser": t.costo_taglio_laser, "costo_taglio_fresa": t.costo_taglio_fresa,
            "costo_ufficio_tecnico": t.costo_ufficio_tecnico, "costo_attrezzaggio": t.costo_attrezzaggio,
            "costo_terzista": t.costo_terzista, "agente": t.agente,
            "provvigione_percentuale": t.provvigione_percentuale, "nome": t.nome,
        }
        for t in catalogo
    }
    return render(
        request,
        "preventivi/preventivo_dettaglio.html",
        {
            "preventivo": preventivo,
            "righe": preventivo.righe.all(),
            "form_riga": RigaPreventivoForm(
                initial={
                    "compilatore": request.user.get_username(),
                    "margine_target_percentuale": 38,
                    "buffer_percentuale": 5,
                    "quantita": 1,
                }
            ),
            "revisioni": Preventivo.objects.filter(Q(radice_id=radice_id) | Q(pk=radice_id)).order_by("versione"),
            "catalogo": catalogo,
            "catalogo_valori": catalogo_valori,
            "listini": Listino.objects.prefetch_related("articoli").all(),
        },
    )


@login_required
def modifica(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    if request.method == "POST":
        form = PreventivoForm(request.POST, instance=preventivo)
        if form.is_valid():
            form.save()
            messages.success(request, "Preventivo aggiornato.")
            return redirect(preventivo.get_absolute_url())
    else:
        form = PreventivoForm(instance=preventivo)
    return render(request, "preventivi/preventivo_form.html", {"form": form, "nuovo": False, "preventivo": preventivo})


@login_required
def cambia_stato(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    if request.method == "POST":
        nuovo_stato = request.POST.get("stato")
        if nuovo_stato in Preventivo.Stato.values:
            preventivo.stato = nuovo_stato
            if nuovo_stato == Preventivo.Stato.ACCETTATO:
                preventivo.data_accettazione = preventivo.data_accettazione or date.today()
            else:
                preventivo.data_accettazione = None
            preventivo.save()
            messages.success(request, "Stato aggiornato.")
    return redirect(preventivo.get_absolute_url())


@login_required
def nuova_revisione(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    if request.method == "POST":
        nuovo_preventivo = preventivo.nuova_revisione(creato_da=request.user)
        messages.success(request, f"Creata la revisione {nuovo_preventivo.versione}.")
        return redirect(nuovo_preventivo.get_absolute_url())
    return render(request, "preventivi/conferma_revisione.html", {"preventivo": preventivo})


@login_required
def riga_nuova(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    if request.method == "POST":
        form = RigaPreventivoForm(request.POST)
        if form.is_valid():
            riga = form.save(commit=False)
            riga.preventivo = preventivo
            riga.save()
            messages.success(request, f'"{riga.nome}" aggiunta al preventivo (€ {riga.prezzo_finale}).')
        else:
            messages.error(request, "Controlla i dati della voce: " + "; ".join(form.errors))
    return redirect(preventivo.get_absolute_url())


@login_required
def riga_modifica(request, pk):
    riga = get_object_or_404(RigaPreventivo.objects.select_related("preventivo"), pk=pk)
    if request.method == "POST":
        form = RigaPreventivoForm(request.POST, instance=riga)
        if form.is_valid():
            form.save()
            messages.success(request, "Voce aggiornata.")
            return redirect(riga.preventivo.get_absolute_url())
    else:
        form = RigaPreventivoForm(instance=riga)
    return render(request, "preventivi/riga_form.html", {"form": form, "riga": riga})


@login_required
def riga_elimina(request, pk):
    riga = get_object_or_404(RigaPreventivo.objects.select_related("preventivo"), pk=pk)
    preventivo = riga.preventivo
    if request.method == "POST":
        riga.delete()
        messages.success(request, "Voce eliminata.")
    return redirect(preventivo.get_absolute_url())


@login_required
def aggiungi_da_listino(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    if request.method == "POST":
        articolo = get_object_or_404(ArticoloListino, pk=request.POST.get("articolo"))
        try:
            quantita = Decimal(request.POST.get("quantita") or "1")
        except InvalidOperation:
            quantita = Decimal("1")
        compilatore = request.POST.get("compilatore", "").strip() or request.user.get_username()
        RigaPreventivo.objects.create(
            preventivo=preventivo,
            nome=f"{articolo.codice} — {articolo.descrizione}",
            unita=articolo.unita,
            quantita=quantita,
            compilatore=compilatore,
            agente="Listino",
            articolo_listino=articolo,
        )
        messages.success(request, f'"{articolo.codice}" aggiunto al preventivo.')
    return redirect(preventivo.get_absolute_url())


@login_required
def stampa(request, pk):
    preventivo = get_object_or_404(Preventivo.objects.prefetch_related("righe"), pk=pk)
    righe = []
    for r in preventivo.righe.all():
        qta = r.quantita or Decimal("1")
        sconto = r.sconto_percentuale or Decimal("0")
        imp_netto_un = (r.prezzo_finale / qta) if qta else r.prezzo_finale
        prezzo_un = imp_netto_un / (1 - sconto / 100) if sconto else imp_netto_un
        righe.append(
            {"riga": r, "unita_abbrev": UNITA_ABBREV.get(r.unita, r.unita.upper()),
             "prezzo_un": prezzo_un, "imp_netto_un": imp_netto_un}
        )
    return render(
        request, "preventivi/stampa.html", {"preventivo": preventivo, "righe": righe, "totale": preventivo.totale}
    )


@login_required
def export_csv(request, pk):
    preventivo = get_object_or_404(Preventivo, pk=pk)
    righe = [
        [
            preventivo.pk, preventivo.numero, preventivo.versione, preventivo.cliente,
            preventivo.azienda_id or "", preventivo.opportunita_id or "", preventivo.stato,
            r.nome, r.unita, r.quantita, r.compilatore, r.agente,
            r.costo_totale if r.costo_totale is not None else "",
            r.prezzo_finale, r.margine_residuo_percentuale if r.margine_residuo_percentuale is not None else "",
            r.creato_il.date(), r.articolo_listino.codice if r.articolo_listino_id else "",
        ]
        for r in preventivo.righe.all()
    ]
    return _csv_response(
        f"preventivo-{preventivo.numero}.csv",
        ["preventivo_id", "numero", "versione", "cliente", "azienda_id", "opportunita_id", "stato",
         "voce", "unita", "quantita", "compilatore", "agente", "costo_totale", "prezzo_finale",
         "margine", "data", "codice_listino"],
        righe,
    )


# --------------------------------------------------------------------- Listini

@login_required
def listini_lista(request):
    termine = request.GET.get("q", "").strip()
    qs = Listino.objects.all()
    if termine:
        qs = qs.filter(Q(nome__icontains=termine) | Q(azienda__ragione_sociale__icontains=termine))
    return render(request, "preventivi/listino_lista.html", {"listini": qs, "termine": termine})


@login_required
def listino_nuovo(request):
    if request.method == "POST":
        form = ListinoForm(request.POST)
        if form.is_valid():
            listino = form.save()
            messages.success(request, "Listino creato.")
            return redirect(listino.get_absolute_url())
    else:
        form = ListinoForm()
    return render(request, "preventivi/listino_form.html", {"form": form, "nuovo": True})


@login_required
def listino_modifica(request, pk):
    listino = get_object_or_404(Listino, pk=pk)
    if request.method == "POST":
        form = ListinoForm(request.POST, instance=listino)
        if form.is_valid():
            form.save()
            messages.success(request, "Listino aggiornato.")
            return redirect(listino.get_absolute_url())
    else:
        form = ListinoForm(instance=listino)
    return render(request, "preventivi/listino_form.html", {"form": form, "nuovo": False, "listino": listino})


@login_required
def listino_elimina(request, pk):
    listino = get_object_or_404(Listino, pk=pk)
    if request.method == "POST":
        listino.delete()
        messages.success(request, "Listino eliminato.")
        return redirect("preventivi:listini_lista")
    return render(request, "preventivi/conferma_elimina.html", {"oggetto": listino, "tipo": "il listino"})


@login_required
def listino_dettaglio(request, pk):
    listino = get_object_or_404(Listino, pk=pk)
    termine = request.GET.get("q", "").strip()
    articoli = listino.articoli.all()
    if termine:
        articoli = articoli.filter(Q(codice__icontains=termine) | Q(descrizione__icontains=termine))
    return render(
        request,
        "preventivi/listino_dettaglio.html",
        {
            "listino": listino,
            "articoli": articoli,
            "termine": termine,
            "form": ArticoloListinoForm(initial={"codice": listino.prossimo_codice()}),
        },
    )


@login_required
def articolo_nuovo(request, pk):
    listino = get_object_or_404(Listino, pk=pk)
    if request.method == "POST":
        form = ArticoloListinoForm(request.POST)
        if form.is_valid():
            articolo = form.save(commit=False)
            articolo.listino = listino
            try:
                articolo.save()
                messages.success(request, f'Articolo "{articolo.codice}" creato.')
            except IntegrityError:
                messages.error(request, f'Esiste già un articolo con codice "{articolo.codice}" in questo listino.')
        else:
            messages.error(request, "Controlla i dati dell'articolo.")
    return redirect(listino.get_absolute_url())


@login_required
def articolo_modifica(request, pk):
    articolo = get_object_or_404(ArticoloListino.objects.select_related("listino"), pk=pk)
    if request.method == "POST":
        form = ArticoloListinoForm(request.POST, instance=articolo)
        if form.is_valid():
            form.save()
            messages.success(request, "Articolo aggiornato.")
            return redirect(articolo.listino.get_absolute_url())
    else:
        form = ArticoloListinoForm(instance=articolo)
    return render(request, "preventivi/articolo_form.html", {"form": form, "articolo": articolo})


@login_required
def articolo_elimina(request, pk):
    articolo = get_object_or_404(ArticoloListino.objects.select_related("listino"), pk=pk)
    listino = articolo.listino
    if request.method == "POST":
        articolo.delete()
        messages.success(request, "Articolo eliminato.")
    return redirect(listino.get_absolute_url())


# -------------------------------------------------------------------- Catalogo

@login_required
def catalogo_lista(request):
    return render(
        request,
        "preventivi/catalogo_lista.html",
        {"catalogo": VoceCatalogo.objects.all(), "form": VoceCatalogoForm()},
    )


@login_required
def catalogo_nuovo(request):
    if request.method == "POST":
        form = VoceCatalogoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Template salvato nel catalogo.")
        else:
            messages.error(request, "Controlla i dati del template.")
    return redirect("preventivi:catalogo_lista")


@login_required
def catalogo_elimina(request, pk):
    voce = get_object_or_404(VoceCatalogo, pk=pk)
    if request.method == "POST":
        voce.delete()
        messages.success(request, "Template eliminato.")
    return redirect("preventivi:catalogo_lista")
