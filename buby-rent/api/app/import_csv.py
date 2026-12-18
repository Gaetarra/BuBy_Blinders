"""Importa veicoli, prenotazioni e segnalazioni da CSV rilanciabili."""

import argparse
import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import case, select

from .availability import ha_sovrapposizioni
from .crypto import blind_index
from .database import SessionLocal
from .models import (
    STATI_ATTIVI,
    STATI_MANUTENZIONE,
    STATI_PRENOTAZIONE,
    STATI_VEICOLO,
    TIPI_VEICOLO,
    Cliente,
    Manutenzione,
    Prenotazione,
    Sede,
    Segnalazione,
    Tariffa,
    Veicolo,
)
from .services.tariffe import foto_tipologia_default

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FORMATO_DATE = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M")

# Codici delle 5 sedi DAI; per sedi nuove si deriva dal nome (prime 3 lettere).
CODICI_SEDI = {
    "Torino Lingotto": "TOR",
    "Alba": "ALB",
    "Bardonecchia": "BAR",
    "Stresa": "STR",
    "Casale Monferrato": "CAS",
}


def _codice_sede(nome: str) -> str:
    return CODICI_SEDI.get(nome, nome[:3].upper())


@dataclass
class Report:
    importate: int = 0
    saltate: list[tuple[int, str]] = field(default_factory=list)


def leggi_csv(percorso: str) -> list[dict[str, str]]:
    with open(percorso, newline="", encoding="utf-8-sig") as file:
        righe = file.read().splitlines()
    if not righe:
        return []
    delimitatore = ";" if righe[0].count(";") > righe[0].count(",") else ","
    return [
        {(chiave or "").strip().lower(): (valore or "").strip() for chiave, valore in riga.items()}
        for riga in csv.DictReader(righe, delimiter=delimitatore)
    ]


def _obbligatorio(riga: dict[str, str], campo: str) -> str:
    valore = riga.get(campo, "")
    if not valore:
        raise ValueError(f"campo obbligatorio mancante: {campo}")
    return valore


def _data(valore: str) -> datetime:
    try:
        data = datetime.fromisoformat(valore)
    except ValueError:
        for formato in FORMATO_DATE:
            try:
                data = datetime.strptime(valore, formato)
                break
            except ValueError:
                continue
        else:
            raise ValueError("data non valida")
    return (
        data.astimezone(timezone.utc).replace(tzinfo=None)
        if data.tzinfo
        else data
    )


def _per_riga(db, righe, funzione) -> Report:
    report = Report()
    for numero, riga in enumerate(righe, start=2):
        try:
            if funzione(riga):
                report.importate += 1
            else:
                report.saltate.append((numero, "gia presente"))
        except ValueError as errore:
            report.saltate.append((numero, str(errore)))
    db.commit()
    return report


def importa_veicoli(db, righe) -> Report:
    def importa(riga):
        targa = _obbligatorio(riga, "targa").upper()
        tipo = _obbligatorio(riga, "tipo").lower()
        stato = (riga.get("stato") or "disponibile").lower()
        if tipo not in TIPI_VEICOLO or stato not in STATI_VEICOLO:
            raise ValueError("tipo o stato non valido")
        veicolo_esistente = db.scalar(select(Veicolo).where(Veicolo.targa == targa))
        sede_nome = _obbligatorio(riga, "sede")

        # Risolve tariffa_id da codice_tariffa (priorità: attiva, specifica della sede, più recente)
        codice_tariffa = (riga.get("codice_tariffa") or "").upper() or None
        tariffa_id = None
        if codice_tariffa:
            priorita_sede = case((Tariffa.sede == sede_nome, 0), else_=1)
            tariffa = db.scalar(
                select(Tariffa)
                .where(
                    Tariffa.codice_tariffa == codice_tariffa,
                    Tariffa.sede.in_((sede_nome, "")),
                )
                .order_by(
                    Tariffa.attiva.desc(),
                    priorita_sede,
                    Tariffa.valido_dal.desc(),
                )
                .limit(1)
            )
            if tariffa:
                tariffa_id = tariffa.id

        # Campi opzionali da flotta_con_tariffe.csv
        codice_veicolo = riga.get("codice_veicolo") or riga.get("id_veicolo") or None  # id_veicolo DAI (es. TOR-01)
        codice_asset = riga.get("codice_asset") or None
        marca = riga.get("marca") or None
        modello = riga.get("modello") or None
        tipologia = riga.get("tipologia") or None
        alimentazione = riga.get("alimentazione") or None
        posti = int(riga.get("posti")) if riga.get("posti") else None
        anno_immatricolazione = int(riga.get("anno_immatricolazione")) if riga.get("anno_immatricolazione") else None
        km_iniziali = int(riga.get("km_iniziali")) if riga.get("km_iniziali") else 0
        km_val = int(riga.get("km") or 0)

        if veicolo_esistente:
            # Completa eventuali metadati mancanti senza ricreare il record
            for campo, valore in (
                ("tariffa_id", tariffa_id),
                ("codice_veicolo", codice_veicolo),
                ("codice_asset", codice_asset),
                ("marca", marca),
                ("modello", modello),
                ("tipologia", tipologia),
                ("alimentazione", alimentazione),
                ("posti", posti),
                ("anno_immatricolazione", anno_immatricolazione),
            ):
                if getattr(veicolo_esistente, campo) is None and valore is not None:
                    setattr(veicolo_esistente, campo, valore)
            if veicolo_esistente.km_iniziali == 0 and km_iniziali > 0:
                veicolo_esistente.km_iniziali = km_iniziali
            if km_val > veicolo_esistente.km:
                veicolo_esistente.km = km_val
            db.flush()
            return False

        sede = db.scalar(select(Sede).where(Sede.nome == sede_nome))
        if sede is None:
            sede = Sede(codice=_codice_sede(sede_nome), nome=sede_nome, citta=riga.get("citta") or sede_nome)
            db.add(sede)
            db.flush()

        db.add(
            Veicolo(
                sede_id=sede.id,
                tariffa_id=tariffa_id,
                tipo=tipo,
                targa=targa,
                codice_veicolo=codice_veicolo,
                codice_asset=codice_asset,
                marca=marca,
                modello=modello,
                tipologia=tipologia,
                alimentazione=alimentazione,
                posti=posti,
                anno_immatricolazione=anno_immatricolazione,
                km_iniziali=km_iniziali,
                km=km_val,
                stato=stato,
            )
        )
        db.flush()
        return True

    return _per_riga(db, righe, importa)


def importa_tariffe(db, righe) -> Report:
    report = Report()
    for numero, riga in enumerate(righe, start=2):
        try:
            codice = _obbligatorio(riga, "codice_tariffa").upper()
            tipo = _obbligatorio(riga, "tipo_veicolo").lower()
            categoria = _obbligatorio(riga, "categoria_tariffaria")
            valido_dal = date.fromisoformat(_obbligatorio(riga, "valido_dal"))
            valido_al = date.fromisoformat(_obbligatorio(riga, "valido_al"))
            if tipo not in TIPI_VEICOLO or valido_al < valido_dal:
                raise ValueError("tipo veicolo o periodo tariffario non valido")

            attiva_raw = _obbligatorio(riga, "attiva").lower()
            if attiva_raw not in {"true", "false", "1", "0", "si", "no"}:
                raise ValueError("valore attiva non valido")
            attiva = attiva_raw in {"true", "1", "si"}

            def _dec(key):
                v = riga.get(key) or ""
                return Decimal(v) if v else None

            def _int(key):
                v = riga.get(key) or ""
                return int(v) if v else None

            tariffa_giorno_eur = _dec("tariffa_giorno_eur") or Decimal("0")
            tariffa_weekend_2gg_eur = _dec("tariffa_weekend_2gg_eur")
            tariffa_settimana_eur = _dec("tariffa_settimana_eur")
            tariffa_mezza_giornata_eur = _dec("tariffa_mezza_giornata_eur")
            km_inclusi_giorno = _int("km_inclusi_giorno")
            costo_extra_km_eur = _dec("costo_extra_km_eur") or Decimal("0")
            supplemento_km_illimitati_giorno_eur = _dec("supplemento_km_illimitati_giorno_eur")
            assistenza_stradale_giorno_eur = _dec("assistenza_stradale_giorno_eur") or Decimal("15.00")
            cauzione_eur = _dec("cauzione_eur") or Decimal("0")
            franchigia_danni_eur = _dec("franchigia_danni_eur")
            franchigia_furto_eur = _dec("franchigia_furto_eur")
            coeff_bassa_stagione = _dec("coeff_bassa_stagione") or Decimal("1.00")
            coeff_alta_stagione = _dec("coeff_alta_stagione") or Decimal("1.00")
            mesi_alta_stagione = riga.get("mesi_alta_stagione") or None
            mesi_bassa_stagione = riga.get("mesi_bassa_stagione") or None
            sconto_durata_3gg_pct = _int("sconto_durata_3gg_pct") or 0
            sconto_azienda_pct = _int("sconto_azienda_pct") or 0
            sconto_max_promo_pct = _int("sconto_max_promo_pct") or 0
            sconto_cumulabile_raw = (riga.get("sconto_cumulabile") or "").lower()
            sconto_cumulabile = sconto_cumulabile_raw in {"true", "1", "si", "yes"}
            supplemento_one_way_eur = _dec("supplemento_one_way_eur")
            tolleranza_ritardo_min = _int("tolleranza_ritardo_min")
            penale_ritardo_ora_eur = _dec("penale_ritardo_ora_eur")
            aliquota_iva_pct = _dec("aliquota_iva_pct") or Decimal("22")
            iva_inclusa_raw = (riga.get("iva_inclusa") or "").lower()
            iva_inclusa = iva_inclusa_raw in {"true", "1", "si", "yes"}

            sede = riga.get("sede") or ""
            tariffa = db.scalar(
                select(Tariffa).where(
                    Tariffa.codice_tariffa == codice,
                    Tariffa.tipo_veicolo == tipo,
                    Tariffa.categoria_tariffaria == categoria,
                    Tariffa.sede == sede,
                    Tariffa.valido_dal == valido_dal,
                    Tariffa.valido_al == valido_al,
                )
            )
            if tariffa is None:
                tariffa = Tariffa(
                    codice_tariffa=codice,
                    tipo_veicolo=tipo,
                    categoria_tariffaria=categoria,
                    sede=sede,
                    valido_dal=valido_dal,
                    valido_al=valido_al,
                )
                db.add(tariffa)

            # Aggiorna tutti i campi
            tariffa.tariffa_giorno_eur = tariffa_giorno_eur
            tariffa.tariffa_weekend_2gg_eur = tariffa_weekend_2gg_eur
            tariffa.tariffa_settimana_eur = tariffa_settimana_eur
            tariffa.tariffa_mezza_giornata_eur = tariffa_mezza_giornata_eur
            tariffa.km_inclusi_giorno = km_inclusi_giorno
            tariffa.costo_extra_km_eur = costo_extra_km_eur
            tariffa.supplemento_km_illimitati_giorno_eur = supplemento_km_illimitati_giorno_eur
            tariffa.assistenza_stradale_giorno_eur = assistenza_stradale_giorno_eur
            tariffa.foto_tipologia_url = (
                (riga.get("foto_tipologia_url") or "").strip()
                or foto_tipologia_default(categoria)
            )
            tariffa.cauzione_eur = cauzione_eur
            tariffa.franchigia_danni_eur = franchigia_danni_eur
            tariffa.franchigia_furto_eur = franchigia_furto_eur
            tariffa.coeff_bassa_stagione = coeff_bassa_stagione
            tariffa.coeff_alta_stagione = coeff_alta_stagione
            tariffa.mesi_alta_stagione = mesi_alta_stagione
            tariffa.mesi_bassa_stagione = mesi_bassa_stagione
            tariffa.sconto_durata_3gg_pct = sconto_durata_3gg_pct
            tariffa.sconto_azienda_pct = sconto_azienda_pct
            tariffa.sconto_max_promo_pct = sconto_max_promo_pct
            tariffa.sconto_cumulabile = sconto_cumulabile
            tariffa.supplemento_one_way_eur = supplemento_one_way_eur
            tariffa.tolleranza_ritardo_min = tolleranza_ritardo_min
            tariffa.penale_ritardo_ora_eur = penale_ritardo_ora_eur
            tariffa.aliquota_iva_pct = aliquota_iva_pct
            tariffa.iva_inclusa = iva_inclusa
            tariffa.attiva = attiva

            report.importate += 1
        except (ValueError, TypeError) as errore:
            report.saltate.append((numero, str(errore)))
    db.commit()
    return report


def importa_prenotazioni(db, righe) -> Report:
    def importa(riga):
        email = _obbligatorio(riga, "email_cliente").lower()
        if not EMAIL.match(email):
            raise ValueError("email non valida")
        targa = _obbligatorio(riga, "targa").upper()
        inizio, fine = _data(_obbligatorio(riga, "inizio")), _data(_obbligatorio(riga, "fine"))
        stato = (riga.get("stato") or "conclusa").lower()
        veicolo = db.scalar(select(Veicolo).where(Veicolo.targa == targa))
        if veicolo is None:
            raise ValueError("veicolo non trovato")
        if fine <= inizio or stato not in STATI_PRENOTAZIONE:
            raise ValueError("date o stato non validi")
        if stato in STATI_ATTIVI and db.scalar(
            select(ha_sovrapposizioni(veicolo.id, inizio, fine))
        ):
            raise ValueError("sovrapposizione con prenotazione attiva")
        cliente = db.scalar(select(Cliente).where(Cliente.email_idx == blind_index(email)))
        if cliente is None:
            cliente = Cliente(
                tipo="privato",
                nome=riga.get("nome_cliente") or "Cliente importato",
                email=email,
            )
            db.add(cliente)
            db.flush()
        codice_esterno = riga.get("codice_esterno") or riga.get("id_noleggio") or None
        esistente = (
            db.scalar(select(Prenotazione.id).where(Prenotazione.codice_esterno == codice_esterno))
            if codice_esterno
            else None
        )
        if not esistente:
            esistente = db.scalar(
                select(Prenotazione.id).where(
                    Prenotazione.veicolo_id == veicolo.id,
                    Prenotazione.cliente_id == cliente.id,
                    Prenotazione.inizio == inizio,
                    Prenotazione.fine == fine,
                )
            )
        if esistente:
            return False
        if stato == "in_corso" and veicolo.stato == "disponibile":
            veicolo.stato = "noleggiato"

        # Campi opzionali da DAI CSV
        sede_ritiro_nome = riga.get("sede_ritiro") or veicolo.sede.nome
        sede_riconsegna_nome = riga.get("sede_riconsegna") or veicolo.sede.nome
        sede_ritiro = db.scalar(select(Sede).where(Sede.nome == sede_ritiro_nome))
        sede_riconsegna = db.scalar(select(Sede).where(Sede.nome == sede_riconsegna_nome))
        if sede_ritiro is None:
            sede_ritiro = Sede(codice=_codice_sede(sede_ritiro_nome), nome=sede_ritiro_nome, citta=sede_ritiro_nome)
            db.add(sede_ritiro)
            db.flush()
        if sede_riconsegna is None:
            sede_riconsegna = Sede(codice=_codice_sede(sede_riconsegna_nome), nome=sede_riconsegna_nome, citta=sede_riconsegna_nome)
            db.add(sede_riconsegna)
            db.flush()

        canale = (riga.get("canale") or "web").lower()
        formula_tariffa = riga.get("formula_tariffa") or None
        creata_il = _data(riga.get("creata_il")) if riga.get("creata_il") else None
        riconsegna_effettiva_il = _data(riga.get("riconsegna_effettiva_il")) if riga.get("riconsegna_effettiva_il") else None
        no_show_raw = (riga.get("no_show") or "").lower()
        no_show = no_show_raw in {"true", "1", "si", "yes"}

        def _dec(key):
            v = riga.get(key) or ""
            return Decimal(v) if v else Decimal("0")

        tariffa_base_eur = _dec("tariffa_base_eur")
        extra_km_eur = _dec("extra_km_eur")
        extra_servizi_eur = _dec("extra_servizi_eur")
        penale_ritardo_eur = _dec("penale_ritardo_eur")
        sconto_eur = _dec("sconto_eur")
        importo_totale_eur = _dec("importo_totale_eur")
        cauzione_eur = _dec("cauzione_eur")

        metodo_pagamento = riga.get("metodo_pagamento") or None
        valutazione_cliente = int(riga.get("valutazione_cliente")) if riga.get("valutazione_cliente") else None
        danni_segnalati_raw = (riga.get("danni_segnalati") or "").lower()
        danni_segnalati = danni_segnalati_raw in {"true", "1", "si", "yes"}
        note_operatore = riga.get("note_operatore") or None

        if stato == "in_corso" and veicolo.stato == "disponibile":
            veicolo.stato = "noleggiato"

        db.add(
            Prenotazione(
                codice_esterno=codice_esterno,
                veicolo_id=veicolo.id,
                cliente_id=cliente.id,
                sede_ritiro_id=sede_ritiro.id,
                sede_riconsegna_id=sede_riconsegna.id,
                canale=canale,
                formula_tariffa=formula_tariffa,
                creata_il=creata_il,
                inizio=inizio,
                fine=fine,
                riconsegna_effettiva_il=riconsegna_effettiva_il,
                stato=stato,
                no_show=no_show,
                tariffa_base_eur=tariffa_base_eur,
                extra_km_eur=extra_km_eur,
                extra_servizi_eur=extra_servizi_eur,
                penale_ritardo_eur=penale_ritardo_eur,
                sconto_eur=sconto_eur,
                importo_totale_eur=importo_totale_eur,
                cauzione_eur=cauzione_eur,
                metodo_pagamento=metodo_pagamento,
                valutazione_cliente=valutazione_cliente,
                danni_segnalati=danni_segnalati,
                note_operatore=note_operatore,
            )
        )
        return True

    return _per_riga(db, righe, importa)


STATI_MANUTENZIONE_DAI = {
    "chiuso": "completata",
    "chiusa": "completata",
    "completata": "completata",
    "in corso": "in_corso",
    "in_corso": "in_corso",
    "programmata": "programmata",
    "annullata": "annullata",
}


def importa_manutenzioni(db, righe) -> Report:
    def importa(riga):
        codice_esterno = riga.get("codice_esterno") or riga.get("id_intervento") or None
        targa = (riga.get("targa") or "").upper()
        codice_veicolo = (riga.get("codice_veicolo") or riga.get("id_veicolo") or "").upper()
        veicolo = None
        if targa:
            veicolo = db.scalar(select(Veicolo).where(Veicolo.targa == targa))
        if veicolo is None and codice_veicolo:
            veicolo = db.scalar(select(Veicolo).where(Veicolo.codice_veicolo == codice_veicolo))
        if veicolo is None:
            raise ValueError("veicolo non trovato")

        stato_raw = (riga.get("stato") or riga.get("stato_intervento") or "completata").strip().lower()
        stato = STATI_MANUTENZIONE_DAI.get(stato_raw)
        if stato not in STATI_MANUTENZIONE:
            raise ValueError("stato manutenzione non valido")

        inizio_raw = riga.get("inizio") or riga.get("data_ingresso") or ""
        fine_raw = riga.get("fine") or riga.get("data_uscita") or ""
        inizio = _data(inizio_raw) if inizio_raw else None
        fine = _data(fine_raw) if fine_raw else None
        if inizio is not None and fine is not None and fine < inizio:
            raise ValueError("fine manutenzione precedente a inizio")

        tipo_intervento = (riga.get("tipo_intervento") or "").strip()[:50] or None
        officina = (riga.get("officina") or "").strip()[:100] or None
        descrizione = (
            riga.get("descrizione")
            or riga.get("descrizione_breve")
            or (f"Intervento {tipo_intervento}" if tipo_intervento else "")
        ).strip()[:500]
        if not descrizione:
            raise ValueError("campo obbligatorio mancante: descrizione")

        if codice_esterno:
            if db.scalar(select(Manutenzione.id).where(Manutenzione.codice_esterno == codice_esterno)):
                return False
        else:
            if db.scalar(
                select(Manutenzione.id).where(
                    Manutenzione.veicolo_id == veicolo.id,
                    Manutenzione.inizio == inizio,
                    Manutenzione.descrizione == descrizione,
                )
            ):
                return False

        codice_pren = riga.get("codice_prenotazione_origine") or riga.get("id_noleggio_origine") or None
        prenotazione_origine_id = (
            db.scalar(select(Prenotazione.id).where(Prenotazione.codice_esterno == codice_pren))
            if codice_pren
            else None
        )

        km_raw = riga.get("km_veicolo") or ""
        km_veicolo = int(float(km_raw)) if km_raw else None
        costo_raw = riga.get("costo_eur") or ""
        costo_eur = Decimal(costo_raw.replace(",", ".")) if costo_raw else None
        addebitato = (riga.get("addebitato_cliente") or "").strip().lower() in {"true", "1", "si", "sì", "yes"}

        if stato == "in_corso" and veicolo.stato == "disponibile":
            veicolo.stato = "in_manutenzione"

        db.add(
            Manutenzione(
                codice_esterno=codice_esterno,
                veicolo_id=veicolo.id,
                prenotazione_origine_id=prenotazione_origine_id,
                tipo_intervento=tipo_intervento,
                officina=officina,
                descrizione=descrizione,
                stato=stato,
                inizio=inizio,
                fine=fine,
                km_veicolo=km_veicolo,
                costo_eur=costo_eur,
                addebitato_cliente=addebitato,
            )
        )
        return True

    return _per_riga(db, righe, importa)


def importa_segnalazioni(db, righe) -> Report:
    def importa(riga):
        email = _obbligatorio(riga, "email_mittente").lower()
        testo = _obbligatorio(riga, "testo")
        targa = _obbligatorio(riga, "targa").upper()
        ricevuta = _data(_obbligatorio(riga, "ricevuta_il"))
        veicolo = db.scalar(select(Veicolo).where(Veicolo.targa == targa))
        if veicolo is None:
            raise ValueError("veicolo non trovato")
        cliente = db.scalar(select(Cliente).where(Cliente.email_idx == blind_index(email)))
        codice_esterno = riga.get("codice_esterno") or riga.get("id_comunicazione") or None
        if codice_esterno:
            if db.scalar(select(Segnalazione.id).where(Segnalazione.codice_esterno == codice_esterno)):
                return False
        else:
            duplicato = db.scalar(
                select(Segnalazione.id).where(
                    Segnalazione.veicolo_id == veicolo.id,
                    Segnalazione.testo == testo[:2000],
                    Segnalazione.creato_il == ricevuta,
                )
            )
            if duplicato:
                return False
        codice_pren = riga.get("codice_prenotazione") or riga.get("id_noleggio") or None
        prenotazione_id = (
            db.scalar(select(Prenotazione.id).where(Prenotazione.codice_esterno == codice_pren))
            if codice_pren
            else None
        )
        db.add(
            Segnalazione(
                codice_esterno=codice_esterno,
                veicolo_id=veicolo.id,
                cliente_id=cliente.id if cliente else None,
                prenotazione_id=prenotazione_id,
                canale=(riga.get("canale") or "").strip().lower()[:30] or None,
                categoria=(riga.get("categoria") or "guasto")[:30],
                oggetto=(riga.get("oggetto") or "").strip()[:200] or None,
                testo=testo[:2000],
                creato_il=ricevuta,
            )
        )
        return True

    return _per_riga(db, righe, importa)


IMPORTATORI = {
    "veicoli": importa_veicoli,
    "prenotazioni": importa_prenotazioni,
    "manutenzioni": importa_manutenzioni,
    "segnalazioni": importa_segnalazioni,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("tipo", choices=IMPORTATORI)
    parser.add_argument("file")
    args = parser.parse_args()
    with SessionLocal() as db:
        report = IMPORTATORI[args.tipo](db, leggi_csv(args.file))
    print(f"Importate: {report.importate}  Saltate: {len(report.saltate)}")
    for numero, motivo in report.saltate[:30]:
        print(f"  riga {numero}: {motivo}")


if __name__ == "__main__":
    main()
