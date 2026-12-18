"""Importa i CSV del team DAI (`dai/export_app`) nell'applicazione.

Uso:
    python -m app.import_dai /dai
    python -m app.import_dai /dai --segnalazioni
    python -m app.import_dai /dai --analytics

I file vanno importati nell'ordine:
tariffe -> veicoli -> prenotazioni -> manutenzioni -> segnalazioni -> analytics.
Le segnalazioni sono importate automaticamente se almeno una riga ha i campi di
classificazione compilati (`categoria`, `urgenza`, `sintesi`, `targa_estratta`);
altrimenti restano escluse salvo opzione esplicita `--segnalazioni`.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from .database import SessionLocal
from .import_csv import IMPORTATORI, importa_tariffe, leggi_csv
from .services.analytics import (
    importa_previsioni_da_csv,
    importa_classificazioni_da_csv,
    importa_kpi_sede_mese,
    importa_previsioni_domanda,
)

CAMPI_CLASSIFICAZIONE = ("categoria", "urgenza", "sintesi", "targa_estratta")


def _trova_file(percorso: Path, sottocartella: str, nome: str) -> Path:
    """Cerca un file export DAI: nel percorso dato, nel padre (es. /dai/export_app -> /dai/kpi) o direttamente nel percorso."""
    candidati = [
        percorso / sottocartella / nome,
        percorso / nome,
        percorso.parent / sottocartella / nome,
    ]
    for candidato in candidati:
        if candidato.is_file():
            return candidato
    return candidati[0]


@dataclass
class EsitoFile:
    tipo: str
    importate: int = 0
    saltate: int = 0
    nota: str = ""


def classificate(righe: list[dict[str, str]]) -> bool:
    """True se almeno una riga ha un campo di classificazione compilato."""
    return any(
        (riga.get(campo) or "").strip()
        for riga in righe
        for campo in CAMPI_CLASSIFICAZIONE
    )


def importa_cartella(
    db, cartella: str | Path, includi_segnalazioni: bool = False, includi_analytics: bool = False
) -> list[EsitoFile]:
    percorso = Path(cartella)
    if not (percorso / "veicoli.csv").is_file() and (
        percorso / "export_app" / "veicoli.csv"
    ).is_file():
        percorso = percorso / "export_app"
    esiti: list[EsitoFile] = []

    # 1. Tariffe PRIMA dei veicoli: serve per risolvere tariffa_id dai codici
    file_tariffe = percorso / "tariffe.csv"
    esito_tariffe: EsitoFile | None = None
    if file_tariffe.is_file():
        report_tariffe = importa_tariffe(db, leggi_csv(str(file_tariffe)))
        esito_tariffe = EsitoFile(
            "tariffe", report_tariffe.importate, len(report_tariffe.saltate)
        )

    # 2. Veicoli e prenotazioni (obbligatori)
    for tipo in ("veicoli", "prenotazioni"):
        file = percorso / f"{tipo}.csv"
        if not file.is_file():
            raise FileNotFoundError(f"file mancante: {file}")
        righe = leggi_csv(str(file))
        if tipo == "veicoli":
            file_flotta = _trova_file(percorso, "files", "flotta_con_tariffe.csv")
            if not file_flotta.is_file():
                file_flotta = _trova_file(percorso, "files", "flotta.csv")
            if file_flotta.is_file():
                metadati_flotta: dict[str, dict[str, str]] = {}
                for riga_f in leggi_csv(str(file_flotta)):
                    chiave = (riga_f.get("targa") or riga_f.get("codice_asset") or "").upper()
                    if not chiave:
                        continue
                    metadati_flotta[chiave] = {
                        "codice_tariffa": riga_f.get("codice_tariffa") or "",
                        "codice_veicolo": riga_f.get("id_veicolo") or riga_f.get("codice_veicolo") or "",
                        "codice_asset": riga_f.get("codice_asset") or "",
                        "marca": riga_f.get("marca") or "",
                        "modello": riga_f.get("modello") or "",
                        "tipologia": riga_f.get("tipologia") or "",
                        "alimentazione": riga_f.get("alimentazione") or "",
                        "posti": riga_f.get("posti") or "",
                        "anno_immatricolazione": riga_f.get("anno_immatricolazione") or "",
                        "km_iniziali": riga_f.get("km_iniziali") or "",
                    }
                for riga in righe:
                    meta = metadati_flotta.get((riga.get("targa") or "").upper())
                    if not meta:
                        continue
                    for campo, valore in meta.items():
                        if valore and not riga.get(campo):
                            riga[campo] = valore
        report = IMPORTATORI[tipo](db, righe)
        esiti.append(EsitoFile(tipo, report.importate, len(report.saltate)))
        if tipo == "veicoli" and esito_tariffe is not None:
            # L'esito tariffe viene riportato subito dopo i veicoli
            esiti.append(esito_tariffe)

    # 2b. Manutenzioni storiche e in corso (se presenti in export_app/)
    file_manutenzioni = percorso / "manutenzioni.csv"
    if file_manutenzioni.is_file():
        report_m = IMPORTATORI["manutenzioni"](db, leggi_csv(str(file_manutenzioni)))
        esiti.append(EsitoFile("manutenzioni", report_m.importate, len(report_m.saltate)))

    # 3. Segnalazioni (automatiche se classificate, altrimenti opzionali con --segnalazioni)
    file_segnalazioni = percorso / "segnalazioni.csv"
    if not file_segnalazioni.is_file():
        esiti.append(EsitoFile("segnalazioni", nota="file assente, saltate"))
    else:
        righe = leggi_csv(str(file_segnalazioni))
        ha_classificazioni = classificate(righe)
        if not includi_segnalazioni and not ha_classificazioni:
            esiti.append(
                EsitoFile(
                    "segnalazioni",
                    nota="saltate: categoria vuota o import non richiesto (--segnalazioni)",
                )
            )
        else:
            report = IMPORTATORI["segnalazioni"](db, righe)
            nota = "" if ha_classificazioni else "attenzione: nessuna categoria, importate come guasto"
            esiti.append(EsitoFile("segnalazioni", report.importate, len(report.saltate), nota))

    # 4. Analytics: previsioni prezzo, classificazioni, KPI e domanda (opzionale)
    if includi_analytics:
        # Previsioni prezzo
        file_previsioni = percorso / "previsioni_prezzo.csv"
        if file_previsioni.is_file():
            righe_previsioni = leggi_csv(str(file_previsioni))
            importate, saltate = importa_previsioni_da_csv(db, righe_previsioni)
            esiti.append(EsitoFile("previsioni_prezzo", importate, saltate))
        else:
            esiti.append(EsitoFile("previsioni_prezzo", nota="file assente, saltate"))

        # Classificazioni segnalazioni
        file_classificazioni = percorso / "classificazioni_segnalazioni.csv"
        if file_classificazioni.is_file():
            righe_classificazioni = leggi_csv(str(file_classificazioni))
            importate, saltate = importa_classificazioni_da_csv(db, righe_classificazioni)
            esiti.append(EsitoFile("classificazioni_segnalazioni", importate, saltate))
        else:
            esiti.append(EsitoFile("classificazioni_segnalazioni", nota="file assente, saltate"))

        # KPI mensili per sede (dai/kpi/kpi_sede_mese.csv)
        file_kpi = _trova_file(percorso, "kpi", "kpi_sede_mese.csv")
        if file_kpi.is_file():
            importate, saltate = importa_kpi_sede_mese(db, leggi_csv(str(file_kpi)))
            esiti.append(EsitoFile("kpi_sede_mese", importate, saltate))
        else:
            esiti.append(EsitoFile("kpi_sede_mese", nota="file assente, saltate"))

        # Previsioni domanda per sede/tipo/settimana (dai/modelli/previsioni.csv)
        file_prev_domanda = _trova_file(percorso, "modelli", "previsioni.csv")
        if file_prev_domanda.is_file():
            importate, saltate = importa_previsioni_domanda(db, leggi_csv(str(file_prev_domanda)))
            esiti.append(EsitoFile("previsioni_domanda", importate, saltate))
        else:
            esiti.append(EsitoFile("previsioni_domanda", nota="file assente, saltate"))

    return esiti


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Importa veicoli, prenotazioni, segnalazioni e analytics dai CSV DAI."
    )
    parser.add_argument("cartella", nargs="?", default="/dai", help="cartella dei CSV (default: /dai)")
    parser.add_argument(
        "--segnalazioni",
        action="store_true",
        help="importa anche segnalazioni.csv, anche se la categoria è vuota",
    )
    parser.add_argument(
        "--analytics",
        action="store_true",
        help="importa anche previsioni, classificazioni, KPI mensili e previsioni domanda",
    )
    args = parser.parse_args()

    try:
        with SessionLocal() as db:
            esiti = importa_cartella(db, args.cartella, args.segnalazioni, args.analytics)
    except FileNotFoundError as errore:
        print(f"Errore: {errore}", file=sys.stderr)
        raise SystemExit(1) from errore

    for esito in esiti:
        riga = f"{esito.tipo:<14} importate: {esito.importate:<5} saltate: {esito.saltate:<5}"
        if esito.nota:
            riga = f"{riga} {esito.nota}"
        print(riga)


if __name__ == "__main__":
    main()