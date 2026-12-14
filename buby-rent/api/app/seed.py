from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .crypto import blind_index
from .models import (
    Cliente,
    Manutenzione,
    Prenotazione,
    Segnalazione,
    Sede,
    Tariffa,
    Utente,
    Veicolo,
)
from .security import hash_password

# Le sedi coincidono con quelle dei dati del team DAI (`dai/export_app`), così
# l'import dei CSV non crea sedi doppie.
# (nome, citta, codice)
SEDI_DEMO = [
    ("Torino Lingotto", "Torino", "TOR"),
    ("Alba", "Alba", "ALB"),
    ("Bardonecchia", "Bardonecchia", "BAR"),
    ("Stresa", "Stresa", "STR"),
    ("Casale Monferrato", "Casale Monferrato", "CAS"),
]

OPERATORI_DEMO = {
    "Torino Lingotto": "operatore.lingotto@buby.it",
    "Alba": "operatore.alba@buby.it",
    "Bardonecchia": "operatore.bardonecchia@buby.it",
    "Stresa": "operatore.stresa@buby.it",
    "Casale Monferrato": "operatore.casale-monferrato@buby.it",
}

CONFIGURAZIONE_FLOTTA = [
    ("auto", "TO"),
    ("auto", "TO"),
    ("furgone", "TO"),
    ("ebike", "EB"),
    ("auto", "TO"),
    ("ebike", "EB"),
    ("auto", "TO"),
    ("furgone", "TO"),
]

STATI_FLOTTA = [
    "disponibile",
    "prenotato",
    "noleggiato",
    "in_manutenzione",
    "disponibile",
    "danneggiato",
    "disponibile",
    "in_trasferimento",
]

NOMI_CLIENTI = [
    "Giulia Ferrero",
    "Luca Rinaldi",
    "Marta Gallo",
    "Officine Dora",
    "Andrea Serra",
    "Elisa Marino",
    "Paolo Rossetti",
    "Studio Mole",
    "Chiara Costa",
    "Davide Bruno",
    "Sara Villa",
    "Logistica Po",
]


def carica_tariffe_demo(
    db: Session, percorso: Path = Path("/dai/export_app/tariffe.csv")
) -> None:
    """Associa i soli mezzi mock alle tariffe base DAI attive per tipo.

    I veicoli importati mantengono le proprie categorie e associazioni tariffarie.
    """
    if not percorso.is_file():
        return
    from .import_csv import importa_tariffe, leggi_csv

    importa_tariffe(db, leggi_csv(str(percorso)))
    codici = {"auto": "UTI", "furgone": "FPC", "ebike": "BTR"}
    oggi = date.today()
    tariffe = {
        tariffa.codice_tariffa: tariffa
        for tariffa in db.scalars(
            select(Tariffa).where(
                Tariffa.attiva.is_(True),
                Tariffa.sede == "",
                Tariffa.valido_dal <= oggi,
                Tariffa.valido_al >= oggi,
            ).order_by(Tariffa.valido_dal, Tariffa.id)
        )
    }
    for sede in db.scalars(select(Sede)):
        for indice, (tipo, prefisso) in enumerate(CONFIGURAZIONE_FLOTTA, start=1):
            veicolo = db.scalar(select(Veicolo).where(
                Veicolo.sede_id == sede.id,
                Veicolo.targa == f"{prefisso}-{sede.id}{indice:02d}",
                Veicolo.tipo == tipo,
                Veicolo.tariffa_id.is_(None),
            ))
            tariffa = tariffe.get(codici[tipo])
            if veicolo is not None and tariffa is not None:
                veicolo.tariffa_id = tariffa.id
    db.commit()


def carica_modelli_demo(
    db: Session, percorso: Path = Path("/dai/files/flotta_con_tariffe.csv")
) -> None:
    """Completa i nomi dei soli mock con modelli DAI della stessa categoria.

    Preferisce modelli della stessa sede, poi usa il catalogo della medesima
    tariffa. Non associa il mock all'identità del veicolo originale del CSV.
    """
    if not percorso.is_file():
        return
    from .import_csv import leggi_csv

    catalogo = {}
    for riga in leggi_csv(str(percorso)):
        tipo = {"e-bike": "ebike"}.get(riga.get("tipo_mezzo"), riga.get("tipo_mezzo"))
        marca = (riga.get("marca") or "").strip()
        modello = (riga.get("modello") or "").strip()
        codice = (riga.get("codice_tariffa") or "").strip()
        if not marca or not modello or not codice:
            continue
        for sede_codice in (riga.get("id_sede"), None):
            modelli = catalogo.setdefault((tipo, codice, sede_codice), [])
            if (marca, modello) not in modelli:
                modelli.append((marca, modello))

    tariffe = {tariffa.id: tariffa.codice_tariffa for tariffa in db.scalars(select(Tariffa))}
    for sede in db.scalars(select(Sede)):
        contatori = {}
        for indice, (tipo, prefisso) in enumerate(CONFIGURAZIONE_FLOTTA, start=1):
            veicolo = db.scalar(select(Veicolo).where(
                Veicolo.sede_id == sede.id,
                Veicolo.targa == f"{prefisso}-{sede.id}{indice:02d}",
                Veicolo.tipo == tipo,
            ))
            if veicolo is None or (veicolo.marca and veicolo.modello):
                continue
            codice = tariffe.get(veicolo.tariffa_id)
            modelli = catalogo.get((tipo, codice, sede.codice)) or catalogo.get((tipo, codice, None), [])
            modelli = [
                (marca, modello) for marca, modello in modelli
                if (not veicolo.marca or veicolo.marca == marca)
                and (not veicolo.modello or veicolo.modello == modello)
            ]
            if not modelli:
                continue
            posizione = contatori.get(tipo, 0)
            veicolo.marca, veicolo.modello = modelli[posizione % len(modelli)]
            contatori[tipo] = posizione + 1
    db.commit()


def _carica_flotta_demo(db: Session, sedi: list[Sede]) -> None:
    veicoli = [
        Veicolo(
            sede_id=sede.id,
            tipo=tipo,
            targa=f"{targa}-{sede.id}{indice:02d}",
            stato=STATI_FLOTTA[indice % len(STATI_FLOTTA)],
            km=(800 + indice * 140) if tipo == "ebike" else 9000 + indice * 1875,
        )
        for sede in sedi
        for indice, (tipo, targa) in enumerate(CONFIGURAZIONE_FLOTTA, start=1)
    ]
    db.add_all(veicoli)
    db.flush()
    clienti = [
        Cliente(
            tipo="azienda" if indice % 4 == 0 else "privato",
            nome=nome,
            email=f"cliente{indice}@demo.bubyrent.it",
        )
        for indice, nome in enumerate(NOMI_CLIENTI, start=1)
    ]
    db.add_all(clienti)
    db.flush()
    adesso = datetime.now(timezone.utc).replace(tzinfo=None)
    prenotazioni = [
        Prenotazione(
            veicolo_id=veicolo.id,
            cliente_id=clienti[indice % len(clienti)].id,
            sede_ritiro_id=veicolo.sede_id,
            sede_riconsegna_id=veicolo.sede_id,
            canale="web",
            inizio=adesso + timedelta(days=indice - 4),
            fine=adesso + timedelta(days=indice - 2),
            stato=("in_corso" if indice % 5 == 0 else "confermata"),
            tariffa_base_eur=50.0,
            importo_totale_eur=50.0,
        )
        for indice, veicolo in enumerate(veicoli)
        if veicolo.stato in {"prenotato", "noleggiato"}
    ]
    db.add_all(prenotazioni)
    db.add_all(
        [
            Manutenzione(
                veicolo_id=veicolo.id,
                descrizione="Tagliando e controllo sicurezza",
                stato="in_corso",
                inizio=adesso - timedelta(days=indice + 2),
            )
            for indice, veicolo in enumerate(veicoli)
            if veicolo.stato == "in_manutenzione"
        ]
    )
    db.add_all(
        [
            Segnalazione(
                veicolo_id=veicolo.id,
                categoria="danno",
                testo="Danno rilevato durante la riconsegna",
                creato_il=adesso - timedelta(days=indice + 3),
            )
            for indice, veicolo in enumerate(veicoli)
            if veicolo.stato == "danneggiato"
        ]
    )
    db.commit()


def carica_dati_mock(db: Session) -> None:
    """Sedi e utenti demo; i dati mock si disattivano con SEED_DATI_MOCK=false."""
    if db.scalar(select(Sede.id).limit(1)) is None:
        sedi = [Sede(nome=nome, citta=citta, codice=codice) for nome, citta, codice in SEDI_DEMO]
        db.add_all(sedi)
        db.flush()
        if settings.seed_dati_mock:
            _carica_flotta_demo(db, sedi)

    if db.scalar(select(Utente.id).limit(1)) is None:
        prima_sede = db.scalar(select(Sede.id).order_by(Sede.id).limit(1))
        db.add_all(
            [
                Utente(
                    email=settings.admin_email,
                    password_hash=hash_password(settings.admin_password),
                    ruolo="admin",
                ),
                Utente(
                    email="operatore@buby.it",
                    password_hash=hash_password(settings.operatore_password),
                    ruolo="operatore",
                    sede_id=prima_sede,
                ),
            ]
        )
        db.commit()

    if settings.seed_dati_mock:
        carica_tariffe_demo(db)
        carica_modelli_demo(db)

    nuovi_operatori = []
    for sede_nome, email in OPERATORI_DEMO.items():
        sede = db.scalar(select(Sede).where(Sede.nome == sede_nome))
        if sede is not None and db.scalar(
            select(Utente.id).where(Utente.email_idx == blind_index(email))
        ) is None:
            nuovi_operatori.append(
                Utente(
                    email=email,
                    password_hash=hash_password(settings.operatore_password),
                    ruolo="operatore",
                    sede_id=sede.id,
                )
            )
    if nuovi_operatori:
        db.add_all(nuovi_operatori)
        db.commit()

    if db.scalar(
        select(Utente.id).where(Utente.email_idx == blind_index(settings.ceo_email))
    ) is None:
        db.add(
            Utente(
                email=settings.ceo_email,
                password_hash=hash_password(settings.ceo_password),
                ruolo="ceo",
            )
        )
        db.commit()
