"""Formula di calcolo prezzo/margine per una riga di preventivo — porting
1:1 di ``calcolaCostoUnitario()``/``recalc()`` dall'artifact JS originale.

Punto non ovvio conservato apposta: i "costi fissi" sono sempre il 38%
fisso del costo di lavorazione, indipendentemente dal margine target
configurabile — il target/buffer entrano solo nel moltiplicatore di
prezzo finale (``(1+target)/(1-buffer)``), non nel calcolo del costo.
"""

from dataclasses import dataclass
from decimal import Decimal

COSTI_FISSI_PERCENTUALE = Decimal("0.38")
FORFAIT_UFFICIO_TECNICO_PERCENTUALE = Decimal("0.05")
FORFAIT_LOGISTICA_PERCENTUALE = Decimal("0.05")

CHIAVI_COSTO = (
    "materiale",
    "lavorazione",
    "taglio_laser",
    "taglio_fresa",
    "ufficio_tecnico",
    "attrezzaggio",
    "terzista",
)


def _dec(v) -> Decimal:
    if v is None:
        return Decimal("0")
    return v if isinstance(v, Decimal) else Decimal(str(v))


@dataclass
class RisultatoCosto:
    costo_unitario: Decimal
    ufficio_tecnico_auto: Decimal | None  # solo per unità "forfait"
    logistica_auto: Decimal | None  # solo per unità "forfait"
    costi_fissi: Decimal


def calcola_costo_unitario(unita: str, costi: dict) -> RisultatoCosto:
    costi = {k: _dec(costi.get(k)) for k in CHIAVI_COSTO}

    if unita == "forfait":
        materiale = costi["terzista"]
        ut_auto = materiale * FORFAIT_UFFICIO_TECNICO_PERCENTUALE
        log_auto = materiale * FORFAIT_LOGISTICA_PERCENTUALE
        lavorazioni = ut_auto + log_auto
        fissi = lavorazioni * COSTI_FISSI_PERCENTUALE
        costo_unitario = materiale + ut_auto + log_auto + fissi
        return RisultatoCosto(costo_unitario, ut_auto, log_auto, fissi)

    materiale = costi["materiale"]
    lavorazioni = (
        costi["lavorazione"] + costi["taglio_laser"] + costi["taglio_fresa"]
        + costi["ufficio_tecnico"] + costi["attrezzaggio"]
    )
    fissi = lavorazioni * COSTI_FISSI_PERCENTUALE
    costo_unitario = materiale + lavorazioni + fissi
    return RisultatoCosto(costo_unitario, None, None, fissi)


@dataclass
class RisultatoRiga:
    costo_unitario: Decimal
    costo_totale: Decimal
    margine_eur: Decimal
    prezzo_finale: Decimal
    provvigione_eur: Decimal
    margine_residuo_eur: Decimal
    margine_residuo_percentuale: Decimal
    margine_ok: bool


def calcola_riga(
    unita: str,
    quantita,
    costi: dict,
    target_percentuale,
    buffer_percentuale,
    provvigione_percentuale,
    sconto_percentuale,
) -> RisultatoRiga:
    """Calcola costo e prezzo finale di una riga di preventivo.

    ``costi`` accetta le chiavi in ``CHIAVI_COSTO`` (mancanti = 0).
    Tutte le percentuali sono espresse in punti (es. 38 per 38%, non 0.38).
    """
    quantita = _dec(quantita)
    esito_costo = calcola_costo_unitario(unita, costi)
    costo_totale = esito_costo.costo_unitario * quantita

    target = _dec(target_percentuale) / 100
    buffer = _dec(buffer_percentuale) / 100
    provvigione = _dec(provvigione_percentuale) / 100
    sconto = _dec(sconto_percentuale) / 100

    moltiplicatore = (1 + target) / (1 - buffer)
    margine_eur = costo_totale * (moltiplicatore - 1)
    prezzo_minimo = costo_totale / (1 - target)
    listino_senza_provvigione = prezzo_minimo / (1 - buffer)
    listino_con_provvigione = (
        listino_senza_provvigione / (1 - provvigione) if provvigione > 0 else listino_senza_provvigione
    )
    prezzo_finale = listino_con_provvigione * (1 - sconto)
    provvigione_eur = prezzo_finale * provvigione
    margine_residuo_eur = prezzo_finale - costo_totale - provvigione_eur
    margine_residuo_percentuale = (
        (margine_residuo_eur / prezzo_finale * 100) if prezzo_finale > 0 else Decimal("0")
    )
    target_effettivo_percentuale = target * 100 * (1 - provvigione)
    margine_ok = (margine_residuo_percentuale + Decimal("0.05")) >= target_effettivo_percentuale

    return RisultatoRiga(
        costo_unitario=esito_costo.costo_unitario,
        costo_totale=costo_totale,
        margine_eur=margine_eur,
        prezzo_finale=prezzo_finale,
        provvigione_eur=provvigione_eur,
        margine_residuo_eur=margine_residuo_eur,
        margine_residuo_percentuale=margine_residuo_percentuale,
        margine_ok=margine_ok,
    )
