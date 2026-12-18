import json
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import FASE_ISPEZIONE, STATI_MANUTENZIONE, STATI_TRASFERIMENTO, STATI_VEICOLO

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class VeicoloOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sede_id: int
    tipo: str
    targa: str
    stato: str
    km: int
    codice_veicolo: str | None = None
    marca: str | None = None
    modello: str | None = None
    tipologia: str | None = None
    alimentazione: str | None = None
    posti: int | None = None
    anno_immatricolazione: int | None = None


class VeicoloDisponibileOut(VeicoloOut):
    supplemento_km_illimitati_giorno_eur: float | None = None
    assistenza_stradale_giorno_eur: float | None = None
    prezzo_giornaliero: float | None = None
    prezzo_settimanale: float | None = None
    sconto: bool = False
    foto_tipologia_url: str | None = None


class SedeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    citta: str


class StatoIn(BaseModel):
    stato: str

    @field_validator("stato")
    @classmethod
    def stato_valido(cls, v: str) -> str:
        if v not in STATI_VEICOLO:
            raise ValueError(f"stato non valido, usa uno tra: {', '.join(STATI_VEICOLO)}")
        return v


class PrenotazioneIn(BaseModel):
    veicolo_id: int
    cliente_id: int | None = Field(
        default=None, description="Solo per operatori e admin; per i clienti e ricavato dal token"
    )
    inizio: datetime
    fine: datetime
    assistenza_stradale: bool = False
    km_illimitati: bool = False

    @model_validator(mode="after")
    def controlla_date(self):
        inizio = (
            self.inizio.astimezone(timezone.utc).replace(tzinfo=None)
            if self.inizio.tzinfo is not None
            else self.inizio
        )
        fine = (
            self.fine.astimezone(timezone.utc).replace(tzinfo=None)
            if self.fine.tzinfo is not None
            else self.fine
        )
        if fine <= inizio:
            raise ValueError("fine deve essere successiva a inizio")
        self.inizio = inizio
        self.fine = fine
        return self


class PrenotazioneProrogaIn(BaseModel):
    nuova_fine: datetime

    @field_validator("nuova_fine")
    @classmethod
    def normalizza_nuova_fine(cls, v: datetime) -> datetime:
        return v.astimezone(timezone.utc).replace(tzinfo=None) if v.tzinfo is not None else v


class PrenotazioneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    veicolo_id: int
    veicolo: VeicoloOut | None = None
    cliente_id: int
    inizio: datetime
    fine: datetime
    stato: str
    assistenza_stradale: bool
    km_illimitati: bool


class IspezioneIn(BaseModel):
    fase: str = Field(default="ritiro")
    km: int | None = Field(default=None, ge=0)
    carburante: int | None = Field(default=None, ge=0, le=100)
    batteria: int | None = Field(default=None, ge=0, le=100)
    foto_id: int | None = None
    note: str | None = Field(default=None, max_length=500)
    danni_rilevati: bool = False

    @field_validator("fase")
    @classmethod
    def fase_valida(cls, v: str) -> str:
        if v not in FASE_ISPEZIONE:
            raise ValueError(f"fase non valida, usa uno tra: {', '.join(FASE_ISPEZIONE)}")
        return v


class IspezioneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    prenotazione_id: int
    fase: str
    km: int | None
    carburante: int | None
    batteria: int | None
    foto_id: int | None
    note: str | None
    creato_il: datetime


class SegnalazioneIn(BaseModel):
    categoria: str = Field(default="guasto", min_length=1, max_length=30)
    testo: str = Field(min_length=1, max_length=1000)
    foto_ids: list[int] = Field(default_factory=list, max_length=5)


class SegnalazioneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    veicolo_id: int | None
    cliente_id: int | None
    categoria: str
    testo: str
    creato_il: datetime | None
    foto_ids: list[int] = Field(default_factory=list)


class ComunicazioneInternaIn(BaseModel):
    testo: str = Field(min_length=1, max_length=2000)
    sede_id: int | None = None
    veicolo_id: int | None = None
    assegnato_a_id: int | None = None


class ComunicazioneInternaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sede_id: int | None
    veicolo_id: int | None
    testo: str
    stato: str
    creato_da_id: int
    assegnato_a_id: int | None
    creato_il: datetime | None


class OperatoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    sede_id: int | None


class ManutenzioneIn(BaseModel):
    descrizione: str = Field(min_length=1, max_length=500)
    stato: str = Field(default="programmata")
    inizio: datetime | None = None
    fine: datetime | None = None

    @field_validator("stato")
    @classmethod
    def stato_valido(cls, v: str) -> str:
        if v not in STATI_MANUTENZIONE:
            raise ValueError(f"stato non valido, usa uno tra: {', '.join(STATI_MANUTENZIONE)}")
        return v

    @model_validator(mode="after")
    def controlla_date(self):
        if self.inizio is not None and self.inizio.tzinfo is not None:
            self.inizio = self.inizio.astimezone(timezone.utc).replace(tzinfo=None)
        if self.fine is not None and self.fine.tzinfo is not None:
            self.fine = self.fine.astimezone(timezone.utc).replace(tzinfo=None)
        if self.inizio is not None and self.fine is not None and self.fine < self.inizio:
            raise ValueError("fine deve essere successiva o uguale a inizio")
        return self


class ManutenzioneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    veicolo_id: int
    veicolo: VeicoloOut | None = None
    descrizione: str
    stato: str
    inizio: datetime | None
    fine: datetime | None


class TrasferimentoIn(BaseModel):
    sede_destinazione_id: int
    inizio: datetime | None = None
    fine: datetime | None = None
    stato: str = Field(default="programmato")
    note: str | None = Field(default=None, max_length=500)

    @field_validator("stato")
    @classmethod
    def stato_valido(cls, v: str) -> str:
        if v not in STATI_TRASFERIMENTO:
            raise ValueError(f"stato non valido, usa uno tra: {', '.join(STATI_TRASFERIMENTO)}")
        return v

    @model_validator(mode="after")
    def controlla_date(self):
        if self.inizio is not None and self.inizio.tzinfo is not None:
            self.inizio = self.inizio.astimezone(timezone.utc).replace(tzinfo=None)
        if self.fine is not None and self.fine.tzinfo is not None:
            self.fine = self.fine.astimezone(timezone.utc).replace(tzinfo=None)
        if self.inizio is not None and self.fine is not None and self.fine < self.inizio:
            raise ValueError("fine deve essere successiva o uguale a inizio")
        return self


class TrasferimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    veicolo_id: int
    veicolo: VeicoloOut | None = None
    sede_origine_id: int
    sede_destinazione_id: int
    inizio: datetime | None
    fine: datetime | None
    stato: str
    note: str | None


class DashboardFlottaOut(BaseModel):
    sede_id: int | None
    veicoli_totali: int
    veicoli_per_stato: dict[str, int]
    veicoli: list[VeicoloOut]
    prenotazioni: list[PrenotazioneOut]


class FermoOut(BaseModel):
    veicolo: VeicoloOut
    priorita: int
    giorni_fermo: int
    motivo: str


class ClienteRiferimento(BaseModel):
    id: int





class RegistrazioneIn(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=150)
    password: str = Field(min_length=8, max_length=72)
    tipo: str = Field(default="privato", pattern="^(privato|azienda)$")
    accetta_privacy: bool = Field(description="Presa visione dell'informativa privacy")

    @field_validator("accetta_privacy")
    @classmethod
    def privacy_accettata(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Per registrarti devi accettare l'informativa privacy")
        return v


class UtenteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    ruolo: str
    cliente_id: int | None
    sede_id: int | None
    email_verificata: bool = False
    mfa_attiva: bool = False


class TokenVerificaIn(BaseModel):
    """Token del link di verifica email ricevuto dal cliente."""

    token: str = Field(min_length=16, max_length=128)


class MfaSetupOut(BaseModel):
    """Segreto TOTP da configurare nell'app authenticator."""

    secret: str
    otpauth_uri: str


class MfaEnableIn(BaseModel):
    """Codice TOTP per attivare il MFA."""

    code: str = Field(min_length=6, max_length=6)


class MfaDisableIn(BaseModel):
    """Password corrente per disattivare il MFA."""

    password: str = Field(min_length=1, max_length=128)


class MfaLoginIn(BaseModel):
    """Challenge del login + codice TOTP o recovery."""

    challenge: str = Field(min_length=16, max_length=128)
    # 6 cifre per il TOTP; i recovery code sono "xxxxxxxx-xxxxxxxx" (17 caratteri)
    code: str = Field(min_length=6, max_length=24)


class MfaEnableOut(BaseModel):
    """Recovery code in chiaro: mostrati una sola volta, poi mai più."""

    recovery_codes: list[str]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: str | None = None


class RefreshTokenIn(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutOut(BaseModel):
    detail: str = "Logout effettuato"


class AggiornaProfiloIn(BaseModel):
    nome: str = Field(min_length=1, max_length=100)


class ClienteDati(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tipo: str
    nome: str
    email: str


class EsportazioneDati(BaseModel):
    """Copia dei dati personali dell'utente (diritto di accesso e portabilita)."""

    utente: UtenteOut
    privacy_versione: str | None
    privacy_accettata_il: datetime | None
    cliente: ClienteDati | None
    prenotazioni: list[PrenotazioneOut]


class UtenteAdminIn(BaseModel):
    """Input per creazione/modifica utente da parte dell'admin.

    ``password`` è obbligatoria in creazione; in modifica se omessa la password
    corrente resta invariata (cambio ruolo/sede senza reset credenziali).
    """
    email: str = Field(pattern=EMAIL_PATTERN, max_length=150)
    password: str | None = Field(default=None, min_length=8, max_length=72)
    ruolo: str = Field(pattern="^(cliente|operatore|ceo|admin)$")
    sede_id: int | None = None
    cliente_id: int | None = None


class UtenteAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    ruolo: str
    cliente_id: int | None
    sede_id: int | None


# ============================================================
# ANALYTICS SCHEMAS (KPI, Previsioni, Classificazioni)
# ============================================================

class KPIBase(BaseModel):
    sede_id: int
    periodo_inizio: datetime
    periodo_fine: datetime
    veicoli_totali: int = 0
    veicoli_disponibili: int = 0
    veicoli_noleggiati: int = 0
    veicoli_in_manutenzione: int = 0
    veicoli_danneggiati: int = 0
    veicoli_in_trasferimento: int = 0
    prenotazioni_totali: int = 0
    prenotazioni_concluse: int = 0
    prenotazioni_annullate: int = 0
    prenotazioni_in_corso: int = 0
    giorni_noleggio_totali: int = 0
    km_percorsi_totali: int = 0
    tasso_utilizzo: float = 0.0
    ricavi_stimati: float = 0.0
    manutenzioni_programmate: int = 0
    manutenzioni_completate: int = 0
    giorni_fermo_manutenzione: int = 0
    segnalazioni_totali: int = 0
    segnalazioni_danni: int = 0
    segnalazioni_guasti: int = 0
    versione_modello: str = "1.0"


class KPIOut(KPIBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    calcolato_il: datetime


class KPIGenerateIn(BaseModel):
    """Input per generazione KPI per tutte le sedi."""
    periodo_inizio: datetime
    periodo_fine: datetime
    versione_modello: str = "1.0"


class PrevisionePrezzoBase(BaseModel):
    sede_id: int
    veicolo_tipo: str = Field(pattern="^(auto|furgone|ebike)$")
    data_inizio: datetime
    data_fine: datetime
    prezzo_giornaliero_previsto: float = Field(ge=0)
    prezzo_settimanale_previsto: float = Field(ge=0)
    confidence_score: float = Field(ge=0, le=1, default=0.8)
    modello_utilizzato: str = "dai_v1"
    features_input: dict | None = None


class PrevisionePrezzoIn(PrevisionePrezzoBase):
    pass


class PrevisionePrezzoOut(PrevisionePrezzoBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    creato_il: datetime
    aggiornato_il: datetime

    @field_validator("features_input", mode="before")
    @classmethod
    def parse_features_input(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return None
        return v


class PrevisionePrezzoQuery(BaseModel):
    sede_id: int | None = None
    veicolo_tipo: str | None = None
    data_da: datetime | None = None
    data_a: datetime | None = None
    limit: int = Field(default=100, le=500)


class ClassificazioneSegnalazioneBase(BaseModel):
    segnalazione_id: int
    categoria_prevista: str = Field(min_length=1, max_length=30)
    urgenza_prevista: str = Field(default="media", pattern="^(bassa|media|alta|critica)$")
    confidence_score: float = Field(ge=0, le=1, default=0.8)
    modello_utilizzato: str = "dai_v1"
    features_estratte: dict | None = None


class ClassificazioneSegnalazioneIn(ClassificazioneSegnalazioneBase):
    pass


class ClassificazioneSegnalazioneOut(ClassificazioneSegnalazioneBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    creato_il: datetime
    validato_da: int | None
    validato_il: datetime | None
    categoria_reale: str | None

    @field_validator("features_estratte", mode="before")
    @classmethod
    def parse_features_estratte(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return None
        return v


class ClassificazioneValidazioneIn(BaseModel):
    categoria_reale: str = Field(min_length=1, max_length=30)
    urgenza_reale: str | None = Field(default=None, pattern="^(bassa|media|alta|critica)$")


class SegnalazioneDashboardOut(SegnalazioneOut):
    veicolo: VeicoloOut | None = None
    oggetto: str | None = None
    canale: str | None = None
    classificazione: ClassificazioneSegnalazioneOut | None = None


class AnalyticsOverviewOut(BaseModel):
    """Panoramica analytics per dashboard CEO."""
    kpi_totali: dict[str, float | int]
    sedi: list[dict]
    previsioni_prossimi_giorni: int
    classificazioni_pending: int


class KpiSedeMeseOut(BaseModel):
    """KPI mensile per sede (export DAI)."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    sede_id: int
    sede_codice: str
    sede_nome: str
    mese: str
    n_veicoli: int
    noleggi_totali: int
    noleggi_effettivi: int
    ricavi_eur: float
    ricavo_medio_eur: float
    giorni_noleggiati: float
    giorni_flotta: float
    giorni_fermo: float
    tasso_utilizzo: float
    tasso_utilizzo_netto: float
    tasso_annullamento: float
    tasso_no_show: float
    interventi_manutenzione: float
    costo_manutenzione_eur: float
    valutazione_media: float
    importato_il: datetime


class PrevisioneDomandaOut(BaseModel):
    """Previsione domanda settimanale per sede e tipo veicolo (export DAI)."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    sede_id: int
    sede_nome: str
    tipo_veicolo: str
    settimana_inizio: datetime
    noleggi_previsti: float
    modello_versione: str
    importato_il: datetime


class FotoOut(BaseModel):
    """Metadati di una foto caricata. Nelle ispezioni si passa ``foto_id``;
    ``url`` (``/foto/{id}``) serve per scaricare il file dopo autorizzazione."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome_originale: str
    mime_type: str
    dimensione: int
    sede_id: int | None
    creato_il: datetime
    url: str = ""

    @model_validator(mode="after")
    def costruisci_url(self):
        if not self.url:
            self.url = f"/foto/{self.id}"
        return self


class AccessLogOut(BaseModel):
    """Voce dell'audit log: nessun dato personale, solo chi/cosa/quando."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    utente_id: int | None
    ruolo: str
    azione: str
    oggetto: str | None
    dettaglio: str | None
    ip: str | None
    creato_il: datetime