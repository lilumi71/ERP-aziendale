"""Logica di business del CRM che non appartiene a una vista o a un modello
specifico — porting 1:1 delle funzioni equivalenti dell'artifact JS
originale (checkPivaFormale, giorniDa, tranchePerLead/addDays)."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import re


@dataclass
class EsitoVerificaPiva:
    esito: str  # "ok" oppure "ko"
    messaggio: str


def verifica_piva_formale(piva: str) -> EsitoVerificaPiva:
    """Valida il carattere di controllo di una Partita IVA italiana (11 cifre).

    Stesso algoritmo di ``checkPivaFormale`` nell'artifact originale.
    """
    cifre = re.sub(r"\D", "", piva or "")
    if len(cifre) != 11:
        return EsitoVerificaPiva("ko", f"Deve avere 11 cifre numeriche (trovate: {len(cifre)}).")

    somma = 0
    for i in range(10):
        d = int(cifre[i])
        if i % 2 == 0:
            somma += d
        else:
            doppio = d * 2
            if doppio > 9:
                doppio -= 9
            somma += doppio

    cifra_controllo = (10 - (somma % 10)) % 10
    if cifra_controllo == int(cifre[10]):
        return EsitoVerificaPiva("ok", "Numero formalmente valido.")
    return EsitoVerificaPiva("ko", "Cifra di controllo non corretta: probabile errore di battitura.")


def giorni_da(d: date) -> int:
    """Numero di giorni trascorsi da ``d`` a oggi (porting di ``giorniDa``)."""
    return (date.today() - d).days


def ultima_attivita(opportunita):
    """Ultima attività registrata su un'opportunità (o None)."""
    return opportunita.attivita.order_by("-data", "-creato_il").first()


def opportunita_ferma(opportunita, soglia_giorni: int = 14) -> bool:
    """True se l'opportunità non ha attività (o l'ultima è vecchia) da più di
    ``soglia_giorni`` giorni — porting della logica "ferma da >14gg" usata
    in Direzione/Oggi nell'artifact."""
    ultima = ultima_attivita(opportunita)
    riferimento = ultima.data if ultima else opportunita.creato_il.date()
    return giorni_da(riferimento) > soglia_giorni


def valore_ponderato_opportunita(opportunita) -> Decimal:
    """Ricavo previsto pesato per la probabilità (100% se non impostata)."""
    ricavo = opportunita.ricavo_previsto or Decimal("0")
    if opportunita.probabilita is not None:
        return ricavo * Decimal(opportunita.probabilita) / Decimal("100")
    return ricavo


MESI_IT = [
    "Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
    "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre",
]


def etichetta_mese(chiave: str) -> str:
    """Formatta una chiave 'AAAA-MM' (o 'senza-data') in etichetta leggibile."""
    if chiave == "senza-data":
        return "Senza data di chiusura"
    anno, mese = chiave.split("-")
    return f"{MESI_IT[int(mese) - 1]} {anno}"


def tranche_per_opportunita(opportunita) -> list[dict]:
    """Calcola le singole tranche di incasso previste per un'opportunità,
    a partire da ``data_chiusura_prevista`` + offset in giorni (porting di
    ``tranchePerLead``/``addDays``).

    Se non sono state impostate percentuali di tranche, l'intero ricavo
    previsto è considerato incassato in un'unica tranche a 0 giorni dalla
    chiusura (stesso comportamento di retrocompatibilità dell'artifact).
    """
    ricavo = opportunita.ricavo_previsto or Decimal("0")
    if not opportunita.data_chiusura_prevista or not ricavo:
        return []

    grezze = [
        (opportunita.tranche1_pct, opportunita.tranche1_giorni),
        (opportunita.tranche2_pct, opportunita.tranche2_giorni),
        (opportunita.tranche3_pct, opportunita.tranche3_giorni),
    ]
    tranche = [(pct, gg or 0) for pct, gg in grezze if pct and pct > 0]
    if not tranche:
        tranche = [(Decimal("100"), 0)]

    return [
        {
            "data": opportunita.data_chiusura_prevista + timedelta(days=int(gg)),
            "importo": ricavo * (Decimal(pct) / Decimal("100")),
        }
        for pct, gg in tranche
    ]
