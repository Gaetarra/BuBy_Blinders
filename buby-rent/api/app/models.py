from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from .crypto import blind_index
from .database import Base
from .encrypted_types import StringaCifrata


def _adesso_utc_senza_fuso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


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
STATI_ATTIVI = ("richiesta", "confermata", "in_corso")
STATI_NON_NOLEGGIABILI = ("in_manutenzione", "danneggiato", "in_trasferimento")
STATI_MANUTENZIONE = ("programmata", "in_corso", "completata", "annullata")
STATI_TRASFERIMENTO = ("programmato", "in_corso", "completato", "annullato")
FASE_ISPEZIONE = ("ritiro", "riconsegna")
RUOLI = ("cliente", "operatore", "ceo", "admin")
STATI_EMAIL = ("da_inviare", "inviata", "errore")


class Sede(Base):
    __tablename__ = "sedi"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100))
    citta: Mapped[str] = mapped_column(String(100))
    veicoli: Mapped[list["Veicolo"]] = relationship(back_populates="sede")


class Veicolo(Base):
    __tablename__ = "veicoli"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    targa: Mapped[str] = mapped_column(String(20), unique=True)
    stato: Mapped[str] = mapped_column(String(20), default="disponibile")
    km: Mapped[int] = mapped_column(Integer, default=0)
    sede: Mapped[Sede] = relationship(back_populates="veicoli")
    segnalazioni: Mapped[list["Segnalazione"]] = relationship(back_populates="veicolo")
    manutenzioni: Mapped[list["Manutenzione"]] = relationship(back_populates="veicolo")
    trasferimenti: Mapped[list["Trasferimento"]] = relationship(back_populates="veicolo")


class Cliente(Base):
    """Anagrafica del cliente. Nome ed email sono cifrati nel database."""

    __tablename__ = "clienti"
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20), default="privato")
    nome: Mapped[str] = mapped_column(StringaCifrata)
    email: Mapped[str] = mapped_column(StringaCifrata)
    email_idx: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    anonimizzato_il: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    segnalazioni: Mapped[list["Segnalazione"]] = relationship(back_populates="cliente")

    @validates("email")
    def _aggiorna_indice(self, key, value):
        value = value.strip().lower()
        self.email_idx = blind_index(value)
        return value


class Prenotazione(Base):
    __tablename__ = "prenotazioni"
    id: Mapped[int] = mapped_column(primary_key=True)
    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clienti.id"), index=True)
    inizio: Mapped[datetime] = mapped_column(DateTime)
    fine: Mapped[datetime] = mapped_column(DateTime)
    stato: Mapped[str] = mapped_column(String(20), default="confermata")
    veicolo: Mapped["Veicolo"] = relationship()
    ispezioni: Mapped[list["Ispezione"]] = relationship(back_populates="prenotazione")


class Ispezione(Base):
    __tablename__ = "ispezioni"
    id: Mapped[int] = mapped_column(primary_key=True)
    prenotazione_id: Mapped[int] = mapped_column(ForeignKey("prenotazioni.id"), index=True)
    fase: Mapped[str] = mapped_column(String(20), default="ritiro")
    km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    carburante: Mapped[int | None] = mapped_column(Integer, nullable=True)
    batteria: Mapped[int | None] = mapped_column(Integer, nullable=True)
    foto_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    prenotazione: Mapped[Prenotazione] = relationship(back_populates="ispezioni")


class Segnalazione(Base):
    __tablename__ = "segnalazioni"
    id: Mapped[int] = mapped_column(primary_key=True)
    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clienti.id"), nullable=True, index=True)
    categoria: Mapped[str] = mapped_column(String(30), default="guasto")
    testo: Mapped[str] = mapped_column(String(1000))
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    veicolo: Mapped[Veicolo] = relationship(back_populates="segnalazioni")
    cliente: Mapped[Cliente | None] = relationship(back_populates="segnalazioni")


class ComunicazioneInterna(Base):
    __tablename__ = "comunicazioni_interne"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int | None] = mapped_column(ForeignKey("sedi.id"), nullable=True, index=True)
    veicolo_id: Mapped[int | None] = mapped_column(ForeignKey("veicoli.id"), nullable=True, index=True)
    testo: Mapped[str] = mapped_column(StringaCifrata)
    stato: Mapped[str] = mapped_column(String(20), default="aperta", index=True)
    creato_da_id: Mapped[int] = mapped_column(ForeignKey("utenti.id"))
    assegnato_a_id: Mapped[int | None] = mapped_column(
        ForeignKey("utenti.id"), nullable=True, index=True
    )
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)


class Manutenzione(Base):
    __tablename__ = "manutenzioni"
    id: Mapped[int] = mapped_column(primary_key=True)
    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True)
    descrizione: Mapped[str] = mapped_column(String(500))
    stato: Mapped[str] = mapped_column(String(20), default="programmata")
    inizio: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fine: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    veicolo: Mapped[Veicolo] = relationship(back_populates="manutenzioni")


class Trasferimento(Base):
    __tablename__ = "trasferimenti"
    id: Mapped[int] = mapped_column(primary_key=True)
    veicolo_id: Mapped[int] = mapped_column(ForeignKey("veicoli.id"), index=True)
    sede_origine_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    sede_destinazione_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    inizio: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fine: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stato: Mapped[str] = mapped_column(String(20), default="programmato")
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    veicolo: Mapped[Veicolo] = relationship(back_populates="trasferimenti")


class Utente(Base):
    __tablename__ = "utenti"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(StringaCifrata)
    email_idx: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    ruolo: Mapped[str] = mapped_column(String(20), default="cliente")
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clienti.id"), nullable=True)
    sede_id: Mapped[int | None] = mapped_column(ForeignKey("sedi.id"), nullable=True)
    privacy_versione: Mapped[str | None] = mapped_column(String(20), nullable=True)
    privacy_accettata_il: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @validates("email")
    def _aggiorna_indice(self, key, value):
        value = value.strip().lower()
        self.email_idx = blind_index(value)
        return value


class EmailDaInviare(Base):
    """Coda applicativa: il worker invia l'email dopo il commit dell'azione."""

    __tablename__ = "email_da_inviare"
    id: Mapped[int] = mapped_column(primary_key=True)
    destinatario: Mapped[str] = mapped_column(StringaCifrata)
    oggetto: Mapped[str] = mapped_column(StringaCifrata)
    corpo: Mapped[str | None] = mapped_column(StringaCifrata, nullable=True)
    stato: Mapped[str] = mapped_column(String(20), default="da_inviare", index=True)
    tentativi: Mapped[int] = mapped_column(Integer, default=0)
    errore: Mapped[str | None] = mapped_column(String(100), nullable=True)
    creata_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    inviata_il: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class KPI(Base):
    """KPI aggregati per sede e periodo."""

    __tablename__ = "kpi"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    periodo_inizio: Mapped[datetime] = mapped_column(DateTime, index=True)
    periodo_fine: Mapped[datetime] = mapped_column(DateTime, index=True)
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

    sede: Mapped[Sede] = relationship()


class PrevisionePrezzo(Base):
    """Previsioni di prezzo per veicolo/sede/data da modelli ML del team DAI."""

    __tablename__ = "previsioni_prezzo"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    veicolo_tipo: Mapped[str] = mapped_column(String(20), index=True)  # auto, furgone, ebike
    data_inizio: Mapped[datetime] = mapped_column(DateTime, index=True)
    data_fine: Mapped[datetime] = mapped_column(DateTime, index=True)
    prezzo_giornaliero_previsto: Mapped[float] = mapped_column(default=0.0)
    prezzo_settimanale_previsto: Mapped[float] = mapped_column(default=0.0)
    confidence_score: Mapped[float] = mapped_column(default=0.0)  # 0-1
    modello_utilizzato: Mapped[str] = mapped_column(String(100), default="dai_v1")
    features_input: Mapped[str | None] = mapped_column(String(2000), nullable=True)  # JSON delle feature
    # Metadati
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    aggiornato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, onupdate=_adesso_utc_senza_fuso)

    sede: Mapped[Sede] = relationship()


class ClassificazioneSegnalazione(Base):
    """Classificazioni automatiche delle segnalazioni dal modello ML DAI."""

    __tablename__ = "classificazioni_segnalazione"
    id: Mapped[int] = mapped_column(primary_key=True)
    segnalazione_id: Mapped[int] = mapped_column(ForeignKey("segnalazioni.id"), unique=True, index=True)
    categoria_prevista: Mapped[str] = mapped_column(String(30), index=True)  # guasto, danno, pulizia, altro
    urgenza_prevista: Mapped[str] = mapped_column(String(20))  # bassa, media, alta, critica
    confidence_score: Mapped[float] = mapped_column(default=0.0)
    modello_utilizzato: Mapped[str] = mapped_column(String(100), default="dai_v1")
    features_estratte: Mapped[str | None] = mapped_column(String(2000), nullable=True)  # JSON
    # Metadati
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)
    validato_da: Mapped[int | None] = mapped_column(ForeignKey("utenti.id"), nullable=True)
    validato_il: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    categoria_reale: Mapped[str | None] = mapped_column(String(30), nullable=True)

    segnalazione: Mapped[Segnalazione] = relationship()
    validatore: Mapped[Utente | None] = relationship()


class KpiSedeMese(Base):
    """KPI mensili per sede, importati dagli export del team DAI (kpi_sede_mese.csv).

    Le colonne rispecchiano il contratto dati DAI congelato al SAL.
    """

    __tablename__ = "kpi_sede_mese"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    sede_codice: Mapped[str] = mapped_column(String(10))  # ALB, BAR, CAS, STR, TOR
    sede_nome: Mapped[str] = mapped_column(String(100))
    mese: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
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
    importato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)

    sede: Mapped[Sede] = relationship()


class PrevisioneDomanda(Base):
    """Previsioni di domanda per sede/tipo/settimana dal modello DAI (previsioni.csv)."""

    __tablename__ = "previsioni_domanda"
    id: Mapped[int] = mapped_column(primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sedi.id"), index=True)
    sede_nome: Mapped[str] = mapped_column(String(100))
    tipo_veicolo: Mapped[str] = mapped_column(String(20), index=True)  # auto, furgone, ebike
    settimana_inizio: Mapped[datetime] = mapped_column(DateTime, index=True)
    noleggi_previsti: Mapped[float] = mapped_column(default=0.0)
    modello_versione: Mapped[str] = mapped_column(String(50), default="ridge_v1")
    importato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)

    sede: Mapped[Sede] = relationship()


class Foto(Base):
    """Metadati delle foto caricate (file su disco, path restituito via /foto/{id})."""

    __tablename__ = "foto"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome_file: Mapped[str] = mapped_column(String(120), unique=True)  # nome random su disco
    nome_originale: Mapped[str] = mapped_column(String(255))  # solo nome, senza percorso
    mime_type: Mapped[str] = mapped_column(String(100))
    dimensione: Mapped[int] = mapped_column(Integer, default=0)  # byte
    caricata_da_id: Mapped[int] = mapped_column(ForeignKey("utenti.id"), index=True)
    sede_id: Mapped[int | None] = mapped_column(ForeignKey("sedi.id"), nullable=True, index=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso)

    caricata_da: Mapped[Utente] = relationship()


class AccessLog(Base):
    """Audit nominativo degli accessi ai dati personali (art. 32 GDPR: tracciabilità).

    NON scrive i dati personali letti: registra solo chi ha fatto cosa e quando.
    """

    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    utente_id: Mapped[int] = mapped_column(ForeignKey("utenti.id"), index=True)
    ruolo: Mapped[str] = mapped_column(String(20))
    azione: Mapped[str] = mapped_column(String(50), index=True)  # lettura_clienti, export_gdpr, cancellazione_gdpr, lettura_dato_cifrato...
    oggetto: Mapped[str | None] = mapped_column(String(120), nullable=True)  # es. "cliente:12", "prenotazione:34" (solo id, mai dati)
    dettaglio: Mapped[str | None] = mapped_column(String(255), nullable=True)  # descrizione senza dati personali
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    creato_il: Mapped[datetime] = mapped_column(DateTime, default=_adesso_utc_senza_fuso, index=True)

    utente: Mapped[Utente] = relationship()
