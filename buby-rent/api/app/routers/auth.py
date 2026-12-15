from datetime import datetime, timezone
import json
import secrets

import jwt

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi import Request

from ..config import settings
from ..crypto import blind_index
from ..database import get_db
from ..email_uscita import accoda_email
from ..deps import richiedi_ruoli, utente_corrente
from ..services import audit
from ..services import mfa as mfa_service
from ..services.audit import CANCELLAZIONE_GDPR, EXPORT_GDPR, RETTIFICA_GDPR
from ..models import STATI_ATTIVI, Cliente, Prenotazione, Utente
from ..schemas import (
    AggiornaProfiloIn,
    ClienteDati,
    EsportazioneDati,
    LogoutOut,
    MfaDisableIn,
    MfaEnableIn,
    MfaEnableOut,
    MfaLoginIn,
    MfaSetupOut,
    PrenotazioneOut,
    RefreshTokenIn,
    RegistrazioneIn,
    Token,
    TokenVerificaIn,
    UtenteOut,
)
from ..security import (
    HASH_FINTO,
    aggiungi_blacklist,
    crea_token,
    genera_refresh_token,
    get_redis,
    hash_password,
    revoca_refresh_token,
    revoca_tutti_refresh_token,
    salva_refresh_token,
    verifica_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# Blocco provvisorio dopo tentativi di accesso falliti (backlog §9.7):
# la chiave vive in Redis con TTL, mai l'email in chiaro (usa il blind index).
LIMITE_TENTATIVI_LOGIN = 5
BLOCCO_LOGIN_SECONDS = 15 * 60
# Validità della challenge MFA tra login e secondo fattore
MFA_CHALLENGE_SECONDS = 5 * 60


def _chiave_login(username: str) -> str:
    return f"buby:login_fail:{blind_index(username)}"


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Verifica email alla registrazione (backlog §9.6): token opaco in Redis con
# TTL, link via coda email esistente. Mai loggare il token né l'email.
VERIFICA_TOKEN_SECONDS = 24 * 60 * 60


def _chiave_verifica(token: str) -> str:
    return f"buby:verify:{token}"


async def _invia_email_verifica(db: Session, utente: Utente) -> None:
    """Genera un token nuovo, lo conserva in Redis e lo manda via coda email."""
    token = secrets.token_urlsafe(32)
    redis = await get_redis()
    await redis.setex(_chiave_verifica(token), VERIFICA_TOKEN_SECONDS, str(utente.id))
    link = f"{settings.public_url}/auth/verifica-email/{token}"
    accoda_email(
        db,
        destinatario=utente.email,
        oggetto="Verifica il tuo indirizzo email · Buby Rent",
        corpo=(
            f"Benvenuto su Buby Rent!\n\nConferma il tuo indirizzo email aprendo questo link "
            f"(valido 24 ore):\n{link}\n\nSe non hai richiesto tu la registrazione, ignora questo messaggio."
        ),
    )


@router.post("/register", response_model=UtenteOut, status_code=201)
async def registrazione(dati: RegistrazioneIn, db: Session = Depends(get_db)):
    indice = blind_index(dati.email)
    esiste = db.scalar(select(Utente.id).where(Utente.email_idx == indice)) or db.scalar(
        select(Cliente.id).where(Cliente.email_idx == indice)
    )
    if esiste:
        raise HTTPException(409, "Email gia registrata")
    cliente = Cliente(tipo=dati.tipo, nome=dati.nome.strip(), email=dati.email)
    db.add(cliente)
    db.flush()
    utente = Utente(
        email=dati.email,
        password_hash=hash_password(dati.password),
        ruolo="cliente",  # operatori e admin non si auto-registrano
        cliente_id=cliente.id,
        privacy_versione=settings.privacy_versione,
        privacy_accettata_il=_adesso(),
    )
    db.add(utente)
    db.commit()
    db.refresh(utente)
    await _invia_email_verifica(db, utente)
    db.commit()
    return utente


@router.get("/verifica-email/{token}", response_class=HTMLResponse)
async def verifica_email_link(token: str, db: Session = Depends(get_db)):
    """Link cliccabile nella mail: verifica one-shot e pagina di conferme."""
    redis = await get_redis()
    chiave = _chiave_verifica(token)
    utente_id = await redis.get(chiave)
    if utente_id is None:
        raise HTTPException(404, "Link di verifica non valido o scaduto")
    await redis.delete(chiave)
    utente = db.get(Utente, int(utente_id))
    if utente is not None and utente.email_verificata_il is None:
        utente.email_verificata_il = _adesso()
        db.commit()
    return HTMLResponse(
        "<html><body style=\"font-family:sans-serif;padding:2rem\">"
        "<h1>Email verificata</h1>"
        "<p>Puoi tornare all'applicazione e accedere con le tue credenziali.</p>"
        "</body></html>"
    )


@router.post("/verifica-email", status_code=204)
async def verifica_email(dati: TokenVerificaIn, db: Session = Depends(get_db)):
    """Stessa verifica del link, ma invocata dal frontend (JSON)."""
    redis = await get_redis()
    chiave = _chiave_verifica(dati.token)
    utente_id = await redis.get(chiave)
    if utente_id is None:
        raise HTTPException(404, "Link di verifica non valido o scaduto")
    await redis.delete(chiave)
    utente = db.get(Utente, int(utente_id))
    if utente is not None and utente.email_verificata_il is None:
        utente.email_verificata_il = _adesso()
        db.commit()


@router.post("/resend-verification", status_code=204)
async def resend_verification(
    utente: Utente = Depends(utente_corrente),
    db: Session = Depends(get_db),
):
    """Rinvia il link di verifica (idempotente se già verificata)."""
    if utente.email_verificata_il is not None:
        return None
    await _invia_email_verifica(db, utente)
    db.commit()


# Senza response_model: con MFA attivo la risposta è {mfa_required, challenge},
# altrimenti il Token ordinario (il frontend distingue per presenza di access_token).
@router.post("/login")
async def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    redis = await get_redis()
    chiave = _chiave_login(form.username)
    tentativi = await redis.get(chiave)
    if tentativi is not None and int(tentativi) >= LIMITE_TENTATIVI_LOGIN:
        raise HTTPException(
            423,
            "Troppi tentativi di accesso falliti: riprova tra qualche minuto",
        )
    utente = db.scalar(select(Utente).where(Utente.email_idx == blind_index(form.username)))
    hash_da_controllare = utente.password_hash if utente else HASH_FINTO
    password_ok = verify_password(form.password, hash_da_controllare)
    if utente is None or not password_ok:
        nuovi = await redis.incr(chiave)
        if nuovi == 1:
            await redis.expire(chiave, BLOCCO_LOGIN_SECONDS)
        raise HTTPException(
            401, "Email o password errate", headers={"WWW-Authenticate": "Bearer"}
        )
    await redis.delete(chiave)  # accesso riuscito: azzera il contatore

    # MFA attivo (backlog §9.7): il login si ferma qui e restituisce una
    # challenge monouso; i token arrivano solo da POST /auth/login/mfa.
    if utente.mfa_attiva and utente.mfa_secret:
        challenge = secrets.token_urlsafe(32)
        await redis.setex(f"buby:mfa:{challenge}", MFA_CHALLENGE_SECONDS, str(utente.id))
        return {"mfa_required": True, "challenge": challenge}

    refresh_token = await genera_refresh_token()
    await salva_refresh_token(utente.id, refresh_token)
    # Restituisce sia access token che refresh token
    # Il frontend deve salvare il refresh_token in memoria (non localStorage)
    return Token(access_token=crea_token(utente.id, utente.ruolo), refresh_token=refresh_token)


@router.post("/login/mfa", response_model=Token)
async def login_mfa(dati: MfaLoginIn, db: Session = Depends(get_db)):
    """Secondo fattore: verifica la challenge del login e il codice TOTP/recovery."""
    redis = await get_redis()
    chiave = f"buby:mfa:{dati.challenge}"
    utente_id = await redis.get(chiave)
    if utente_id is None:
        raise HTTPException(401, "Sessione di verifica MFA scaduta o non valida")
    await redis.delete(chiave)  # one-shot
    utente = db.get(Utente, int(utente_id))
    if utente is None or not utente.mfa_attiva or not utente.mfa_secret:
        raise HTTPException(401, "MFA non attivo per questo utente")

    if not mfa_service.codice_valido(utente.mfa_secret, dati.code):
        nuovo_json = None
        ok, nuovo_json = mfa_service.verifica_recovery(utente.mfa_recovery, dati.code)
        if not ok:
            raise HTTPException(401, "Codice non valido")
        utente.mfa_recovery = nuovo_json  # recovery code consumato
        db.commit()

    refresh_token = await genera_refresh_token()
    await salva_refresh_token(utente.id, refresh_token)
    return Token(access_token=crea_token(utente.id, utente.ruolo), refresh_token=refresh_token)


# --- MFA: configurazione per operatori/admin/CEO (backlog §9.7) ---
RUOLI_MFA = ("operatore", "admin", "ceo")


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(
    utente: Utente = Depends(richiedi_ruoli(*RUOLI_MFA)),
    db: Session = Depends(get_db),
):
    """Genera il segreto TOTP e la URI otpauth per l'app authenticator."""
    secret = mfa_service.nuovo_secret()
    utente.mfa_secret = secret
    utente.mfa_attiva = False
    utente.mfa_recovery = None
    db.commit()
    return MfaSetupOut(
        secret=secret,
        otpauth_uri=mfa_service.otpauth_uri(secret, f"id-{utente.id}"),
    )


@router.post("/mfa/enable", response_model=MfaEnableOut)
def mfa_enable(
    dati: MfaEnableIn,
    utente: Utente = Depends(richiedi_ruoli(*RUOLI_MFA)),
    db: Session = Depends(get_db),
):
    """Conferma con un codice TOTP e attiva il MFA; restituisce i recovery code."""
    if not utente.mfa_secret:
        raise HTTPException(409, "Eseguire prima POST /auth/mfa/setup")
    if not mfa_service.codice_valido(utente.mfa_secret, dati.code):
        raise HTTPException(422, "Codice non valido")
    codici, hash_ = mfa_service.nuovi_recovery_codici()
    utente.mfa_attiva = True
    utente.mfa_recovery = json.dumps(hash_)
    db.commit()
    return MfaEnableOut(recovery_codes=codici)


@router.post("/mfa/disable", status_code=204)
def mfa_disable(
    dati: MfaDisableIn,
    utente: Utente = Depends(richiedi_ruoli(*RUOLI_MFA)),
    db: Session = Depends(get_db),
):
    """Disattiva il MFA; richiede la password corrente."""
    if not verify_password(dati.password, utente.password_hash):
        raise HTTPException(401, "Password non corretta")
    utente.mfa_attiva = False
    utente.mfa_secret = None
    utente.mfa_recovery = None
    db.commit()


@router.post("/refresh", response_model=Token)
async def refresh(dati: RefreshTokenIn, db: Session = Depends(get_db)):
    """Rinnova l'access token usando un refresh token valido (ruota il refresh token)."""
    r = await __import__("redis.asyncio", fromlist=["redis"]).from_url(
        settings.redis_url, encoding="utf-8", decode_responses=True
    )
    try:
        keys = await r.keys(f"refresh:*:{dati.refresh_token}")
        if not keys:
            raise HTTPException(401, "Refresh token non valido o scaduto")
        key = keys[0]
        utente_id = int(key.split(":")[1])
        utente = db.get(Utente, utente_id)
        if utente is None:
            raise HTTPException(401, "Utente non trovato")
        # Ruota il refresh token
        await revoca_refresh_token(utente_id, dati.refresh_token)
        nuovo_refresh = await genera_refresh_token()
        await salva_refresh_token(utente_id, nuovo_refresh)
        return Token(access_token=crea_token(utente.id, utente.ruolo), refresh_token=nuovo_refresh)
    finally:
        await r.close()


@router.post("/logout", response_model=LogoutOut)
async def logout(
    request: Request,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    """Logout: revoca il refresh token e aggiunge l'access token alla blacklist."""
    # Revoca tutti i refresh token dell'utente (single-session)
    await revoca_tutti_refresh_token(utente.id)
    # Aggiunge l'access token corrente alla blacklist
    # Il token viene passato nell'header Authorization
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=[settings.jwt_algorithm],
                options={"require": ["exp", "sub", "jti"]},
            )
            jti = payload.get("jti")
            if jti:
                # TTL = tempo rimanente del token
                exp = payload.get("exp", 0)
                ttl = max(1, int(exp - datetime.now(timezone.utc).timestamp()))
                await aggiungi_blacklist(jti, ttl)
        except jwt.PyJWTError:
            pass  # Token gia invalido, ignoriamo
    return LogoutOut()


@router.get("/me", response_model=UtenteOut)
def profilo(utente: Utente = Depends(utente_corrente)):
    return utente


@router.patch("/me", response_model=ClienteDati)
def rettifica(
    dati: AggiornaProfiloIn,
    request: Request,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    """Diritto di rettifica (art. 16 GDPR): il cliente corregge il proprio nome."""
    cliente = db.get(Cliente, utente.cliente_id) if utente.cliente_id else None
    if cliente is None:
        raise HTTPException(403, "Solo i clienti hanno un profilo anagrafico")
    cliente.nome = dati.nome.strip()
    db.commit()
    db.refresh(cliente)
    # Audit: rettifica di un dato personale (senza scrivere il valore nel log)
    audit.registra_accesso(db, utente, RETTIFICA_GDPR, oggetto=f"cliente:{cliente.id}", request=request)
    return cliente


@router.get("/me/dati", response_model=EsportazioneDati)
def esporta_dati(request: Request, db: Session = Depends(get_db), utente: Utente = Depends(utente_corrente)):
    """Diritto di accesso e portabilita (artt. 15 e 20 GDPR): tutti i dati dell'utente in JSON."""
    cliente = db.get(Cliente, utente.cliente_id) if utente.cliente_id else None
    prenotazioni = []
    if cliente is not None:
        prenotazioni = list(
            db.scalars(
                select(Prenotazione)
                .where(Prenotazione.cliente_id == cliente.id)
                .order_by(Prenotazione.inizio)
            )
        )
    # Audit: export di tutti i dati personali dell'interessato (artt. 15 e 20)
    audit.registra_accesso(
        db, utente, EXPORT_GDPR,
        oggetto=f"utente:{utente.id}",
        dettaglio=f"prenotazioni esportate: {len(prenotazioni)}",
        request=request,
    )
    return EsportazioneDati(
        utente=UtenteOut.model_validate(utente),
        privacy_versione=utente.privacy_versione,
        privacy_accettata_il=utente.privacy_accettata_il,
        cliente=ClienteDati.model_validate(cliente) if cliente else None,
        prenotazioni=[PrenotazioneOut.model_validate(p) for p in prenotazioni],
    )


@router.delete("/me", status_code=204)
def cancella_account(request: Request, db: Session = Depends(get_db), utente: Utente = Depends(utente_corrente)):
    """Diritto alla cancellazione (art. 17 GDPR).

    L'account viene eliminato e l'anagrafica anonimizzata. Le prenotazioni restano, senza
    dati identificativi, perche contratti e fatture vanno conservati per obbligo di legge
    (art. 17, par. 3, lett. b)."""
    if utente.ruolo != "cliente" or utente.cliente_id is None:
        raise HTTPException(403, "Solo i clienti possono cancellare il proprio account da qui")
    attive = db.scalar(
        select(Prenotazione.id)
        .where(
            Prenotazione.cliente_id == utente.cliente_id,
            Prenotazione.stato.in_(STATI_ATTIVI),
            Prenotazione.fine > _adesso(),
        )
        .limit(1)
    )
    if attive:
        raise HTTPException(409, "Hai prenotazioni attive: annullale o attendi la riconsegna")
    cliente = db.get(Cliente, utente.cliente_id)
    cliente.nome = "Utente eliminato"
    cliente.email = f"eliminato-{cliente.id}@anonimo.invalid"
    cliente.anonimizzato_il = _adesso()
    # Audit: cancellazione account e anonimizzazione (art. 17)
    audit.registra_accesso(
        db, utente, CANCELLAZIONE_GDPR,
        oggetto=f"cliente:{cliente.id}",
        dettaglio="account eliminato e anagrafica anonimizzata",
        request=request,
    )
    db.delete(utente)
    db.commit()
    return Response(status_code=204)