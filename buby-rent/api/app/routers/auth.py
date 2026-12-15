from datetime import datetime, timezone
import secrets

import jwt

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi import Request

from ..config import settings
from ..crypto import blind_index
from ..database import get_db
from ..deps import utente_corrente
from ..services import audit
from ..services.audit import CANCELLAZIONE_GDPR, EXPORT_GDPR, RETTIFICA_GDPR
from ..models import STATI_ATTIVI, Cliente, Prenotazione, Utente
from ..schemas import (
    AggiornaProfiloIn,
    ClienteDati,
    EsportazioneDati,
    LogoutOut,
    PrenotazioneOut,
    RefreshTokenIn,
    RegistrazioneIn,
    Token,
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


def _chiave_login(username: str) -> str:
    return f"buby:login_fail:{blind_index(username)}"


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.post("/register", response_model=UtenteOut, status_code=201)
def registrazione(dati: RegistrazioneIn, db: Session = Depends(get_db)):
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
    return utente


@router.post("/login", response_model=Token)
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
    refresh_token = await genera_refresh_token()
    await salva_refresh_token(utente.id, refresh_token)
    # Restituisce sia access token che refresh token
    # Il frontend deve salvare il refresh_token in memoria (non localStorage)
    return Token(access_token=crea_token(utente.id, utente.ruolo), refresh_token=refresh_token)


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