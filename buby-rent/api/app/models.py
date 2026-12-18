from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    CheckConstraint,
    text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from .crypto import blind_index
from .database import Base
from .encrypted_types import StringaCifrata


def _adesso_utc_senza_fuso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --- Costanti dominio ---
TIPI_VEICOLO = ("auto", "furgone", "ebike")
STATI_VEICOLO = (
    "disponibile",
    "prenotato",
    "noleggiato",
    "in_manutenzione",
    "danneggiato",
    "in_trasferimento",
)
STATI_PRENOTAZIONE = ("richiesta", "confermata", "in_corso", "conclusa", "annullata")
STATI_PRENOTAZIONE_ANNULLABILI = ("richiesta", "confermata")
STATI_PRENOTAZIONE_PROROGABILI = ("confermata", "in_corso")
STATI_ATTIVI = ("richiesta", "confermata", "in_corso")
STATI_NON_NOLEGGIABILI = ("in_manutenzione", "danneggiato", "in_trasferimento")
STATI_MANUTENZIONE = ("programmata", "in_corso", "completata", "annullata")
STATI_TRASFERIMENTO = ("programmato", "in_corso", "completato", "annullato")
FASE_ISPEZIONE = ("ritiro", "riconsegna")
RUOLI = ("cliente", "operatore", "ceo", "admin")
STATI_EMAIL = ("da_inviare", "inviata", "errore")
CANALI_PRENOTAZIONE = ("web", "app", "sportello", "telefono", "portale_partner")
FORMULE_TARIFFA = (
    "mezza_giornata",
    "giornaliera",
    "weekend",
    "settimanale",
    "settimanale+giorni",
)
METODI_PAGAMENTO = (
    "carta_di_credito",
    "carta_di_debito",
    "bonifico",
    "contanti",
    "satispay",
    "paypal",
)
CANALI_SEGNALAZIONE = (
    "email",
    "whatsapp",
    "sms",
    "modulo_web",
    "telefonata_trascritta",
)


class Sede(Base):
    __tablename__ = "sedi"

    id: Mapped[int] = mapped_column(primary_key=True)
    codice: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)  # TOR, ALB, BAR, STR, CAS
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    citta: Mapped[str] = mapped_column(String(100), nullable=False)
    provincia: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    cap: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    territorio: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    altitudine_slm_m: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    indirizzo: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    latitudine: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    longitudine: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)

    veicoli: Mapped[list["Veicolo"]] = relationship(back_populates="sede")


class Tariffa(Base):
    """Tariffe complete allineate al contratto dati DAI (buby_core.sql)."""

    __tablename__ = "tariffe"

    __table_args__ = (
        UniqueConstraint(
            "codice_tariffa",
            "tipo_veicolo",
            "categoria_tariffaria",
            "sede",
            "valido_dal",
            "valido_al",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_tariffa: Mapped[str] = mapped_column(String(5), index=True, nullable=False)  # UTI, SUV, BTR...
    tipo_veicolo: Mapped[str] = mapped_column(String(20), nullable=False)  # auto, furgone, ebike
    categoria_tariffaria: Mapped[str] = mapped_column(String(60), nullable=False)
    sede: Mapped[str] = mapped_column(String(100), default="", server_default="", nullable=False)
    foto_tipologia_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Tariffe base (sempre presenti)
    tariffa_giorno_eur: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    tariffa_weekend_2gg_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    tariffa_settimana_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    tariffa_mezza_giornata_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)  # solo e-bike

    # Km inclusi e costi extra
    km_inclusi_giorno: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # NULL per e-bike
    costo_extra_km_eur: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    supplemento_km_illimitati_giorno_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    assistenza_stradale_giorno_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    # Cauzioni e franchigie
    cauzione_eur: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0, nullable=False)
    franchigia_danni_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    franchigia_furto_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    # Coefficienti stagionali
    coeff_bassa_stagione: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=1.00, nullable=False)
    coeff_alta_stagione: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=1.00, nullable=False)
    mesi_alta_stagione: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # es. "06|07|08|09"
    mesi_bassa_stagione: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Sconti
    sconto_durata_3gg_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sconto_azienda_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sconto_max_promo_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sconto_cumulabile: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # One-way
    supplemento_one_way_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    # Ritardi
    tolleranza_ritardo_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    penale_ritardo_ora_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)

    # IVA
    aliquota_iva_pct: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=22, nullable=False)
    iva_inclusa: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Periodo validità
    valido_dal: Mapped[date] = mapped_column(Date, nullable=False)
    valido_al: Mapped[date] = mapped_column(Date, nullable=False)
    attiva: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)


class ExtraServizio(Base):
    """Servizi extra selezionabili in prenotazione (kasko, casco, portabici, navigatore...)."""

    __tablename__ = "extra_servizi"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    attivo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    prenotazioni_extra: Mapped[list["PrenotazioneExtra"]] = relationship(
        back_populates="extra"
    )


class Veicolo(Base):
    __tablename__ = "veicoli"

    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), nullable=False)
    tariffa_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tariffe.id"), nullable=True)

    tipo: Mapped[str] = mapped_column(String(20), nullable=False)  # auto, furgone, ebike
    codice_veicolo: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # id_veicolo DAI (TOR-01)
    targa: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # per e-bike = codice_asset
    codice_asset: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)

    marca: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    modello: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tipologia: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # es. Utilitaria, SUV, E-bike MTB
    alimentazione: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    posti: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    anno_immatricolazione: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    km_iniziali: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    km: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stato: Mapped[str] = mapped_column(String(20), default="disponibile", nullable=False)

    sede: Mapped["Sede"] = relationship(back_populates="veicoli")
    tariffa: Mapped[Optional["Tariffa"]] = relationship()
    segnalazioni: Mapped[list["Segnalazione"]] = relationship(back_populates="veicolo")
    manutenzioni: Mapped[list["Manutenzione"]] = relationship(back_populates="veicolo")
    trasferimenti: Mapped[list["Trasferimento"]] = relationship(back_populates="veicolo")
    prenotazioni: Mapped[list["Prenotazione"]] = relationship(back_populates="veicolo")


class Cliente(Base):
    """Anagrafica del cliente. Dati sensibili cifrati nel database."""

    __tablename__ = "clienti"

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_esterno: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # cliente_id DAI (CL-ALB-0223)
    tipo: Mapped[str] = mapped_column(String(20), default="privato", nullable=False)  # privato, azienda

    nome: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    email: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    email_idx: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    telefono: Mapped[Optional[str]] = mapped_column(StringaCifrata, nullable=True)
    piva: Mapped[Optional[str]] = mapped_column(StringaCifrata, nullable=True)
    comune_residenza: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    anonimizzato_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    segnalazioni: Mapped[list["Segnalazione"]] = relationship(back_populates="cliente")
    prenotazioni: Mapped[list["Prenotazione"]] = relationship(back_populates="cliente")

    @validates("email")
    def _aggiorna_indice_email(self, key, value):
        value = value.strip().lower()
        self.email_idx = blind_index(value)
        return value


class Prenotazione(Base):
    """Prenotazione/noleggio. Allineata ai dati DAI (noleggi)."""

    __tablename__ = "prenotazioni"

    __table_args__ = (
        CheckConstraint("fine > inizio", name="ck_prenotazioni_periodo"),
        CheckConstraint("NOT no_show OR stato = 'annullata'", name="ck_prenotazioni_no_show"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_esterno: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # id_noleggio DAI (NOL-ALB-00001)

    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True, nullable=False)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clienti.id"), index=True, nullable=False)
    sede_ritiro_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), nullable=False)
    sede_riconsegna_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), nullable=False)

    canale: Mapped[str] = mapped_column(String(20), default="web", nullable=False)  # web, app, sportello, telefono, portale_partner
    formula_tariffa: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # mezza_giornata, giornaliera, weekend, settimanale, settimanale+giorni

    creata_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # NULL ammesso: ~6% storico
    inizio: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fine: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    riconsegna_effettiva_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    stato: Mapped[str] = mapped_column(String(20), default="confermata", nullable=False)

    no_show: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)

    # Opzioni extra
    assistenza_stradale: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    km_illimitati: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)

    # Prezzi
    tariffa_base_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    extra_km_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    extra_servizi_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    penale_ritardo_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    sconto_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    importo_totale_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    cauzione_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)

    metodo_pagamento: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    valutazione_cliente: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    danni_segnalati: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    note_operatore: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Extra selezionati (N:N tramite tabella ponte) - usa association object
    extra_selezionati: Mapped[list["PrenotazioneExtra"]] = relationship(
        back_populates="prenotazione", cascade="all, delete-orphan"
    )

    veicolo: Mapped["Veicolo"] = relationship(back_populates="prenotazioni", foreign_keys="Prenotazione.veicolo_id")
    cliente: Mapped["Cliente"] = relationship(back_populates="prenotazioni")
    sede_ritiro: Mapped["Sede"] = relationship(foreign_keys=[sede_ritiro_id])
    sede_riconsegna: Mapped["Sede"] = relationship(foreign_keys=[sede_riconsegna_id])
    ispezioni: Mapped[list["Ispezione"]] = relationship(back_populates="prenotazione")


class PrenotazioneExtra(Base):
    """Tabella ponte N:N per extra selezionati in prenotazione (association object)."""

    __tablename__ = "prenotazione_extra"
    __table_args__ = (UniqueConstraint("prenotazione_id", "extra_id", name="uq_prenotazione_extra"),)

    prenotazione_id: Mapped[int] = mapped_column(
        ForeignKey("prenotazioni.id", ondelete="CASCADE"), primary_key=True
    )
    extra_id: Mapped[int] = mapped_column(ForeignKey("extra_servizi.id"), primary_key=True)

    prenotazione: Mapped["Prenotazione"] = relationship(back_populates="extra_selezionati")
    extra: Mapped["ExtraServizio"] = relationship(back_populates="prenotazioni_extra")


class Ispezione(Base):
    __tablename__ = "ispezioni"

    __table_args__ = (
        UniqueConstraint("prenotazione_id", "fase", name="uq_ispezioni_fase"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    prenotazione_id: Mapped[int] = mapped_column(ForeignKey("prenotazioni.id"), index=True, nullable=False)
    fase: Mapped[str] = mapped_column(String(20), default="ritiro", nullable=False)  # ritiro, riconsegna
    km: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    carburante: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0-100
    batteria: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0-100
    foto_id: Mapped[Optional[int]] = mapped_column(ForeignKey("foto.id"), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, nullable=False)

    prenotazione: Mapped["Prenotazione"] = relationship(back_populates="ispezioni")
    foto: Mapped[Optional["Foto"]] = relationship()


class Segnalazione(Base):
    """Segnalazione/richiesta del CLIENTE."""

    __tablename__ = "segnalazioni"

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_esterno: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # id_comunicazione DAI

    veicolo_id: Mapped[Optional[int]] = mapped_column(ForeignKey("veicoli.id"), nullable=True, index=True)
    cliente_id: Mapped[Optional[int]] = mapped_column(ForeignKey("clienti.id"), nullable=True, index=True)
    prenotazione_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prenotazioni.id"), nullable=True, index=True)

    canale: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # email, whatsapp, sms, modulo_web, telefonata_trascritta
    categoria: Mapped[str] = mapped_column(String(30), default="guasto", nullable=False)
    oggetto: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    testo: Mapped[str] = mapped_column(String(2000), nullable=False)

    creato_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # NULL ammesso: storico senza data

    veicolo: Mapped[Optional["Veicolo"]] = relationship(back_populates="segnalazioni")
    cliente: Mapped[Optional["Cliente"]] = relationship(back_populates="segnalazioni")
    foto: Mapped[list["Foto"]] = relationship("Foto", secondary="segnalazione_foto")

    @property
    def foto_ids(self) -> list[int]:
        """Id delle foto allegate (esposto via SegnalazioneOut, sola lettura)."""
        return [f.id for f in self.foto]


# Link molti-a-molti segnalazione ↔ foto: il wizard cliente allega fino a 5 foto
# al danno (upload via POST /foto, poi foto_ids in POST /veicoli/{id}/segnalazioni).
segnalazione_foto = Table(
    "segnalazione_foto",
    Base.metadata,
    Column("segnalazione_id", ForeignKey("segnalazioni.id", ondelete="CASCADE"), primary_key=True),
    Column("foto_id", ForeignKey("foto.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class ComunicazioneInterna(Base):
    """Note/attività interne di TECNICI e OPERATORI."""

    __tablename__ = "comunicazioni_interne"

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_esterno: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)

    sede_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sedi.id"), nullable=True, index=True)
    veicolo_id: Mapped[Optional[int]] = mapped_column(ForeignKey("veicoli.id"), nullable=True, index=True)
    prenotazione_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prenotazioni.id"), nullable=True, index=True)

    testo: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    stato: Mapped[str] = mapped_column(String(20), default="aperta", index=True, nullable=False)

    creato_da_id: Mapped[int] = mapped_column(ForeignKey("utenti.id"), nullable=False)
    assegnato_a_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("utenti.id", ondelete="SET NULL"), nullable=True, index=True
    )

    creato_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # NULL ammesso: storico senza data


class Manutenzione(Base):
    __tablename__ = "manutenzioni"

    __table_args__ = (
        CheckConstraint("fine IS NULL OR inizio IS NULL OR fine >= inizio", name="ck_manutenzioni_periodo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codice_esterno: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)  # id_intervento DAI

    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True, nullable=False)
    prenotazione_origine_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prenotazioni.id"), nullable=True, index=True)

    tipo_intervento: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # carrozzeria, tagliando, gomme...
    officina: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    descrizione: Mapped[str] = mapped_column(String(500), nullable=False)

    stato: Mapped[str] = mapped_column(String(20), default="programmata", nullable=False)

    inizio: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    fine: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    km_veicolo: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    costo_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    addebitato_cliente: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)

    veicolo: Mapped["Veicolo"] = relationship(back_populates="manutenzioni")


class Trasferimento(Base):
    __tablename__ = "trasferimenti"

    __table_args__ = (
        CheckConstraint("sede_origine_id <> sede_destinazione_id", name="ck_trasferimenti_sedi"),
        CheckConstraint("fine IS NULL OR inizio IS NULL OR fine >= inizio", name="ck_trasferimenti_periodo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True, nullable=False)
    sede_origine_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)
    sede_destinazione_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)

    inizio: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    fine: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    stato: Mapped[str] = mapped_column(String(20), default="programmato", nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    veicolo: Mapped["Veicolo"] = relationship(back_populates="trasferimenti")
    sede_origine: Mapped["Sede"] = relationship(foreign_keys=[sede_origine_id])
    sede_destinazione: Mapped["Sede"] = relationship(foreign_keys=[sede_destinazione_id])


class Utente(Base):
    __tablename__ = "utenti"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    email_idx: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    ruolo: Mapped[str] = mapped_column(String(20), default="cliente", nullable=False)
    cliente_id: Mapped[Optional[int]] = mapped_column(ForeignKey("clienti.id"), nullable=True, unique=True)
    sede_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sedi.id"), nullable=True)
    privacy_versione: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    privacy_accettata_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    email_verificata_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # MFA TOTP per operatori/admin/CEO (backlog §9.7): il segreto è materiale di
    # credenziale → cifrato (StringaCifrata) e incluso in rotate_keys.CAMPI_CIFRATI.
    # mfa_recovery conserva gli hash bcrypt dei recovery code monouso (JSON).
    mfa_secret: Mapped[Optional[str]] = mapped_column(StringaCifrata, nullable=True)
    mfa_attiva: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    mfa_recovery: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    @property
    def email_verificata(self) -> bool:
        """True se l'indirizzo email è stato confermato via link (backlog §9.6)."""
        return self.email_verificata_il is not None

    @validates("email")
    def _aggiorna_indice(self, key, value):
        value = value.strip().lower()
        self.email_idx = blind_index(value)
        return value


class EmailDaInviare(Base):
    """Coda applicativa: il worker invia l'email dopo il commit dell'azione."""

    __tablename__ = "email_da_inviare"

    id: Mapped[int] = mapped_column(primary_key=True)
    destinatario: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    oggetto: Mapped[str] = mapped_column(StringaCifrata, nullable=False)
    corpo: Mapped[Optional[str]] = mapped_column(StringaCifrata, nullable=True)
    stato: Mapped[str] = mapped_column(String(20), default="da_inviare", index=True, nullable=False)
    tentativi: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errore: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    creata_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, nullable=False)
    inviata_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


# --- Tabelle Analytics (output DAI) ---

class KPI(Base):
    """KPI aggregati per sede e periodo (calcolati dall'app, non importati da DAI)."""

    __tablename__ = "kpi"

    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)
    periodo_inizio: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    periodo_fine: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)

    # Utilizzo flotta
    veicoli_totali: Mapped[int] = mapped_column(Integer, default=0)
    veicoli_disponibili: Mapped[int] = mapped_column(Integer, default=0)
    veicoli_noleggiati: Mapped[int] = mapped_column(Integer, default=0)
    veicoli_in_manutenzione: Mapped[int] = mapped_column(Integer, default=0)
    veicoli_danneggiati: Mapped[int] = mapped_column(Integer, default=0)
    veicoli_in_trasferimento: Mapped[int] = mapped_column(Integer, default=0)

    # Prenotazioni
    prenotazioni_totali: Mapped[int] = mapped_column(Integer, default=0)
    prenotazioni_concluse: Mapped[int] = mapped_column(Integer, default=0)
    prenotazioni_annullate: Mapped[int] = mapped_column(Integer, default=0)
    prenotazioni_in_corso: Mapped[int] = mapped_column(Integer, default=0)

    # Utilizzo
    giorni_noleggio_totali: Mapped[int] = mapped_column(Integer, default=0)
    km_percorsi_totali: Mapped[int] = mapped_column(Integer, default=0)
    tasso_utilizzo: Mapped[float] = mapped_column(default=0.0)  # %

    # Ricavi (stimati)
    ricavi_stimati: Mapped[float] = mapped_column(default=0.0)

    # Manutenzioni
    manutenzioni_programmate: Mapped[int] = mapped_column(Integer, default=0)
    manutenzioni_completate: Mapped[int] = mapped_column(Integer, default=0)
    giorni_fermo_manutenzione: Mapped[int] = mapped_column(Integer, default=0)

    # Segnalazioni
    segnalazioni_totali: Mapped[int] = mapped_column(Integer, default=0)
    segnalazioni_danni: Mapped[int] = mapped_column(Integer, default=0)
    segnalazioni_guasti: Mapped[int] = mapped_column(Integer, default=0)

    # Metadati
    calcolato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    versione_modello: Mapped[str] = mapped_column(String(50), default="1.0")

    sede: Mapped["Sede"] = relationship()


class PrevisionePrezzo(Base):
    """Previsioni di prezzo per veicolo/sede/data da modelli ML del team DAI."""

    __tablename__ = "previsioni_prezzo"

    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)
    veicolo_tipo: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # auto, furgone, ebike
    data_inizio: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    data_fine: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    prezzo_giornaliero_previsto: Mapped[float] = mapped_column(default=0.0)
    prezzo_settimanale_previsto: Mapped[float] = mapped_column(default=0.0)
    confidence_score: Mapped[float] = mapped_column(default=0.0)  # 0-1
    modello_utilizzato: Mapped[str] = mapped_column(String(100), default="dai_v1")
    features_input: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)  # JSON

    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    aggiornato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, onupdate=_adesso_utc_senza_fuso)

    sede: Mapped["Sede"] = relationship()


class ClassificazioneSegnalazione(Base):
    """Classificazioni automatiche delle segnalazioni dal modello ML DAI."""

    __tablename__ = "classificazioni_segnalazione"

    id: Mapped[int] = mapped_column(primary_key=True)
    segnalazione_id: Mapped[int] = mapped_column(ForeignKey("segnalazioni.id"), unique=True, index=True, nullable=False)
    categoria_prevista: Mapped[str] = mapped_column(String(30), index=True, nullable=False)  # guasto, danno, pulizia, altro
    urgenza_prevista: Mapped[str] = mapped_column(String(20), nullable=False)  # bassa, media, alta, critica
    confidence_score: Mapped[float] = mapped_column(default=0.0)
    modello_utilizzato: Mapped[str] = mapped_column(String(100), default="dai_v1")
    features_estratte: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)  # JSON

    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    validato_da: Mapped[Optional[int]] = mapped_column(ForeignKey("utenti.id", ondelete="SET NULL"), nullable=True)
    validato_il: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    categoria_reale: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    segnalazione: Mapped["Segnalazione"] = relationship()
    validatore: Mapped[Optional["Utente"]] = relationship()


class KpiSedeMese(Base):
    """KPI mensili per sede, importati dagli export del team DAI (kpi_sede_mese.csv)."""

    __tablename__ = "kpi_sede_mese"

    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)
    sede_codice: Mapped[str] = mapped_column(String(10), nullable=False)  # ALB, BAR, CAS, STR, TOR
    sede_nome: Mapped[str] = mapped_column(String(100), nullable=False)
    mese: Mapped[str] = mapped_column(String(7), index=True, nullable=False)  # YYYY-MM

    n_veicoli: Mapped[int] = mapped_column(Integer, default=0)
    noleggi_totali: Mapped[int] = mapped_column(Integer, default=0)
    noleggi_effettivi: Mapped[int] = mapped_column(Integer, default=0)
    ricavi_eur: Mapped[float] = mapped_column(default=0.0)
    ricavo_medio_eur: Mapped[float] = mapped_column(default=0.0)
    giorni_noleggiati: Mapped[float] = mapped_column(default=0.0)
    giorni_flotta: Mapped[float] = mapped_column(default=0.0)
    giorni_fermo: Mapped[float] = mapped_column(default=0.0)
    tasso_utilizzo: Mapped[float] = mapped_column(default=0.0)
    tasso_utilizzo_netto: Mapped[float] = mapped_column(default=0.0)
    tasso_annullamento: Mapped[float] = mapped_column(default=0.0)
    tasso_no_show: Mapped[float] = mapped_column(default=0.0)
    interventi_manutenzione: Mapped[float] = mapped_column(default=0.0)
    costo_manutenzione_eur: Mapped[float] = mapped_column(default=0.0)
    valutazione_media: Mapped[float] = mapped_column(default=0.0)

    importato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, nullable=False)

    sede: Mapped["Sede"] = relationship()


class PrevisioneDomanda(Base):
    """Previsioni di domanda per sede/tipo/settimana dal modello DAI (previsioni.csv)."""

    __tablename__ = "previsioni_domanda"

    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True, nullable=False)
    sede_nome: Mapped[str] = mapped_column(String(100), nullable=False)
    tipo_veicolo: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # auto, furgone, ebike
    settimana_inizio: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    noleggi_previsti: Mapped[float] = mapped_column(default=0.0)
    modello_versione: Mapped[str] = mapped_column(String(50), default="ridge_v1")

    importato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, nullable=False)

    sede: Mapped["Sede"] = relationship()


class Foto(Base):
    """Metadati delle foto caricate (file su disco, path restituito via /foto/{id})."""

    __tablename__ = "foto"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome_file: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)  # nome random su disco
    nome_originale: Mapped[str] = mapped_column(String(255), nullable=False)  # solo nome, senza percorso
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    dimensione: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    caricata_da_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("utenti.id", ondelete="SET NULL"), index=True, nullable=True
    )
    sede_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sedi.id"), nullable=True, index=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, nullable=False)

    caricata_da: Mapped["Utente"] = relationship()


class AccessLog(Base):
    """Audit nominativo degli accessi ai dati personali (art. 32 GDPR: tracciabilità).

    NON scrive i dati personali letti: registra solo chi ha fatto cosa e quando.
    """

    __tablename__ = "access_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    utente_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("utenti.id", ondelete="SET NULL"), index=True, nullable=True
    )
    ruolo: Mapped[str] = mapped_column(String(20), nullable=False)
    azione: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # lettura_clienti, export_gdpr, cancellazione_gdpr, lettura_dato_cifrato...
    oggetto: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # es. "cliente:12", "prenotazione:34" (solo id, mai dati)
    dettaglio: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # descrizione senza dati personali
    ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, index=True, nullable=False)

    utente: Mapped["Utente"] = relationship()


# Indici aggiuntivi (le FK non sono indicizzate in automatico)
Index("ix_veicoli_sede_stato", Veicolo.sede_id, Veicolo.stato)
Index("ix_veicoli_tariffa", Veicolo.tariffa_id)
Index("ix_prenotazioni_veicolo_periodo", Prenotazione.veicolo_id, Prenotazione.inizio, Prenotazione.fine)
Index("ix_prenotazioni_cliente", Prenotazione.cliente_id)
Index("ix_prenotazioni_sede_ritiro", Prenotazione.sede_ritiro_id, Prenotazione.inizio)
Index(
    "ix_prenotazioni_attive",
    Prenotazione.veicolo_id, Prenotazione.inizio, Prenotazione.fine,
    postgresql_where=Prenotazione.stato.in_(("richiesta", "confermata", "in_corso")),
)
Index("ix_prenotazione_extra_extra", PrenotazioneExtra.extra_id)
Index("ix_ispezioni_foto", Ispezione.foto_id)
Index("ix_segnalazioni_veicolo", Segnalazione.veicolo_id)
Index("ix_segnalazioni_cliente", Segnalazione.cliente_id)
Index("ix_segnalazioni_prenotazione", Segnalazione.prenotazione_id)
Index("ix_comunicazioni_sede_stato", ComunicazioneInterna.sede_id, ComunicazioneInterna.stato)
Index("ix_comunicazioni_assegnato", ComunicazioneInterna.assegnato_a_id)
Index("ix_manutenzioni_veicolo_inizio", Manutenzione.veicolo_id, Manutenzione.inizio)
Index("ix_manutenzioni_tipo", Manutenzione.tipo_intervento)
Index("ix_trasferimenti_veicolo", Trasferimento.veicolo_id)
# Indice parziale solo per PostgreSQL; SQLite non lo supporta
# Si crea via DDL in produzione
# Index("ix_email_da_inviare_stato", EmailDaInviare.stato, postgresql_where=EmailDaInviare.stato != "inviata")
Index("ix_access_log_utente_data", AccessLog.utente_id, AccessLog.creato_il)
Index("ix_prev_domanda_sede_settimana", PrevisioneDomanda.sede_id, PrevisioneDomanda.tipo_veicolo, PrevisioneDomanda.settimana_inizio)
Index("ix_classif_categoria", ClassificazioneSegnalazione.categoria_prevista, ClassificazioneSegnalazione.urgenza_prevista)