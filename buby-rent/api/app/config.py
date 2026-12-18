import os

DEV_SECRET = "dev-secret-non-usare-in-produzione"
DEV_ENCRYPTION_KEY = "sWNVrAd6w3geUFBEpC_szVX7CYnnl-Cbo4IjLnK59aA="
DEV_BLIND_KEY = "dev-blind-index-key-non-usare-in-produzione"


def parse_cors_origins(value: str | None) -> list[str]:
    origins = [origin.strip().rstrip("/") for origin in (value or "").split(",") if origin.strip()]
    if "*" in origins:
        raise ValueError("CORS_ORIGINS deve contenere origini esplicite, non '*'.")
    return origins or ["http://localhost:3000"]


class Settings:
    environment: str = os.getenv("ENVIRONMENT") or "development"
    database_url: str = os.getenv("DATABASE_URL") or "sqlite:///./dev.db"
    # Sprint 1 roadmap scalabilità: replica in sola lettura per dashboard/analytics.
    # Vuota = le letture usano lo stesso engine delle scritture (default e test).
    database_read_url: str = os.getenv("DATABASE_READ_URL") or ""
    # URL diretto al primario: migrazioni e seed non passano da PgBouncer.
    # Vuota = database_url.
    database_url_direct: str = os.getenv("DATABASE_URL_DIRECT") or ""
    cors_origins: list[str] = parse_cors_origins(os.getenv("CORS_ORIGINS"))
    api_log_file: str = os.getenv("API_LOG_FILE") or "logs/api.log"

    secret_key: str = os.getenv("SECRET_KEY") or DEV_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = int(os.getenv("ACCESS_TOKEN_MINUTES") or "60")

    # cifratura dei dati personali: la PRIMA chiave cifra, tutte servono per decifrare
    encryption_keys: list[str] = [
        k.strip()
        for k in (os.getenv("ENCRYPTION_KEYS") or DEV_ENCRYPTION_KEY).split(",")
        if k.strip()
    ]
    blind_index_key: str = os.getenv("BLIND_INDEX_KEY") or DEV_BLIND_KEY

    privacy_versione: str = "1.0"  # versione dell'informativa accettata alla registrazione

    # dati demo: false se il database viene popolato con i CSV del team DAI
    seed_dati_mock: bool = (
        os.getenv("SEED_DATI_MOCK") or "true"
    ).strip().lower() not in {"false", "0", "no"}

    admin_email: str = os.getenv("ADMIN_EMAIL") or "admin@buby.it"
    admin_password: str = os.getenv("ADMIN_PASSWORD") or "admin12345"
    operatore_password: str = os.getenv("OPERATORE_PASSWORD") or "operatore12345"
    ceo_email: str = os.getenv("CEO_EMAIL") or "buby@buby.it"
    ceo_password: str = os.getenv("CEO_PASSWORD") or "buby12345"
    smtp_host: str = os.getenv("SMTP_HOST") or "localhost"
    smtp_port: int = int(os.getenv("SMTP_PORT") or "1025")
    smtp_user: str = os.getenv("SMTP_USER") or ""
    smtp_password: str = os.getenv("SMTP_PASSWORD") or ""
    smtp_starttls: bool = (os.getenv("SMTP_STARTTLS") or "false").lower() == "true"
    mail_from: str = os.getenv("MAIL_FROM") or "noreply@buby.it"
    poll_seconds: int = int(os.getenv("POLL_SECONDS") or "15")

    # Upload foto (cartella su disco) e ora del job giornaliero di retention
    upload_dir: str = os.getenv("UPLOAD_DIR") or "uploads"
    retention_hour: int = int(os.getenv("RETENTION_HOUR") or "3")

    # Storage foto S3-compatible (MinIO in demo, Cloudflare R2 in produzione).
    # Con queste variabili vuote si usa il filesystem locale (UPLOAD_DIR):
    # è il comportamento dei test; la demo usa MinIO via compose (profile s3).
    s3_endpoint: str = os.getenv("S3_ENDPOINT") or ""
    s3_bucket: str = os.getenv("S3_BUCKET") or ""
    s3_access_key: str = os.getenv("S3_ACCESS_KEY") or ""
    s3_secret_key: str = os.getenv("S3_SECRET_KEY") or ""
    s3_region: str = os.getenv("S3_REGION") or "us-east-1"
    s3_url_scadenza_secondi: int = int(os.getenv("S3_URL_SCADENZA_SECONDS") or "600")

    # Redis per refresh token e blacklist JWT
    redis_url: str = os.getenv("REDIS_URL") or "redis://redis:6379"

    # URL pubblico dell'API: base dei link di verifica email nelle mail in uscita
    public_url: str = os.getenv("PUBLIC_URL") or "http://localhost:8000"

    # Artefatto ML portabile per la classificazione live delle segnalazioni
    # (vuoto = ricerca automatica in /dai/modelli/ e dai/modelli/; "disabled" = spento)
    classificatore_model_path: str = os.getenv("CLASSIFICATORE_MODEL_PATH") or ""


settings = Settings()