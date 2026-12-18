#!/usr/bin/env bash
set -euo pipefail

# Script per caricare i dati reali del team DAI (150 veicoli, 11.306 prenotazioni, 3.329 clienti)
# nell'applicazione Buby Rent, allineando le 5 sedi (Torino Lingotto, Alba, Bardonecchia, Stresa, Casale Monferrato).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/docker-compose.yml" ]]; then
    COMPOSE_DIR="$SCRIPT_DIR"
    REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
else
    COMPOSE_DIR="$SCRIPT_DIR/buby-rent"
    REPO_ROOT="$SCRIPT_DIR"
fi

ENV_FILE="$REPO_ROOT/.env"

echo "=========================================================="
echo " Buby Rent - Procedura Caricamento Dati DAI"
echo "=========================================================="
echo "Cartella progetto: $COMPOSE_DIR"
echo "File ambiente:     $ENV_FILE"

# 1. Verifica file .env
if [[ ! -f "$ENV_FILE" ]]; then
    echo "==> File $ENV_FILE non trovato. Copio da .env.example..."
    cp -n "$COMPOSE_DIR/.env.example" "$ENV_FILE"
fi

# Assicura SEED_DATI_MOCK=false nel file .env
if grep -q "^SEED_DATI_MOCK=" "$ENV_FILE"; then
    sed -i 's/^SEED_DATI_MOCK=.*/SEED_DATI_MOCK=false/' "$ENV_FILE"
else
    echo "SEED_DATI_MOCK=false" >> "$ENV_FILE"
fi
echo "==> SEED_DATI_MOCK impostato su 'false' in $ENV_FILE"

# Evita conversione di percorsi container (es. /dai) sotto Git Bash / MSYS su Windows
export MSYS_NO_PATHCONV=1

cd "$COMPOSE_DIR"

# 2. Rileva comando Compose attivo (verifica che il daemon risponda; usa ../.env relativo per compatibilità Windows/spazi)
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.dev.yml)
if command -v docker &>/dev/null && docker info &>/dev/null && docker compose version &>/dev/null; then
    COMPOSE=(docker compose "${COMPOSE_FILES[@]}" --env-file ../.env)
elif command -v podman &>/dev/null && podman info &>/dev/null && podman compose version &>/dev/null; then
    COMPOSE=(podman compose "${COMPOSE_FILES[@]}" --env-file ../.env)
elif command -v podman-compose &>/dev/null && podman info &>/dev/null; then
    COMPOSE=(podman-compose "${COMPOSE_FILES[@]}" --env-file ../.env)
else
    echo "Errore: nessun daemon Docker o Podman attivo trovato." >&2
    exit 1
fi
echo "==> Runtime Compose: ${COMPOSE[*]}"

# 3. Reset database
echo ""
echo "==> 1. Reset database (down -v per cancellare volumi e dati mock)..."
"${COMPOSE[@]}" down -v

# 4. Avvio container
echo ""
echo "==> 2. Avvio servizi (con le 5 sedi DAI e utenti demo, senza flotta mock)..."
"${COMPOSE[@]}" up -d --build

# 5. Attesa API pronta
echo ""
echo "==> 3. Attesa avvio API (/health)..."
PRONTO=0
for i in {1..45}; do
    if "${COMPOSE[@]}" exec -T api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" &>/dev/null; then
        echo "API pronta dopo circa $((i * 2)) secondi."
        PRONTO=1
        break
    fi
    sleep 2
done

if [[ "$PRONTO" -ne 1 ]]; then
    echo "Attenzione: l'API non ha risposto in tempo al controllo di salute." >&2
fi

# 6. Import dati DAI
echo ""
echo "==> 4. Importazione dataset DAI (/dai)..."
EXTRA_ARGS=()
for arg in "$@"; do
    case "$arg" in
        --segnalazioni|--analytics)
            EXTRA_ARGS+=("$arg")
            echo "Opzione attiva: $arg"
            ;;
        *)
            echo "Opzione non riconosciuta ignorata: $arg" >&2
            ;;
    esac
done

"${COMPOSE[@]}" exec -T api python -m app.import_dai /dai ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}

# 7. Verifica volumi nel DB
echo ""
echo "==> 5. Verifica volumi caricati nel database:"
"${COMPOSE[@]}" exec -T api python -c '
from sqlalchemy import select, func
from app.database import SessionLocal
from app.models import (
    ClassificazioneSegnalazione,
    Cliente,
    KpiSedeMese,
    Manutenzione,
    Prenotazione,
    PrevisioneDomanda,
    PrevisionePrezzo,
    Sede,
    Segnalazione,
    Veicolo,
)

with SessionLocal() as db:
    sedi = db.scalar(select(func.count(Sede.id)))
    veicoli = db.scalar(select(func.count(Veicolo.id)))
    prenotazioni = db.scalar(select(func.count(Prenotazione.id)))
    manutenzioni = db.scalar(select(func.count(Manutenzione.id)))
    clienti = db.scalar(select(func.count(Cliente.id)))
    segnalazioni = db.scalar(select(func.count(Segnalazione.id)))
    classificazioni = db.scalar(select(func.count(ClassificazioneSegnalazione.id)))
    kpi = db.scalar(select(func.count(KpiSedeMese.id)))
    prev_domanda = db.scalar(select(func.count(PrevisioneDomanda.id)))
    prev_prezzo = db.scalar(select(func.count(PrevisionePrezzo.id)))

    print(f"  • Sedi:               {sedi} (attese: 5)")
    print(f"  • Veicoli:            {veicoli} (attesi: 150)")
    print(f"  • Prenotazioni:       {prenotazioni} (attese: 11306)")
    print(f"  • Manutenzioni:       {manutenzioni} (attese: 1864)")
    print(f"  • Clienti:            {clienti} (attesi: 3329)")
    print(f"  • Segnalazioni:       {segnalazioni} (attese: 3439)")
    print(f"  • Classificazioni ML: {classificazioni}")
    print(f"  • KPI DAI mensili:    {kpi}")
    print(f"  • Previsioni domanda: {prev_domanda}")
    print(f"  • Previsioni prezzo:  {prev_prezzo}")
'

echo ""
echo "=========================================================="
echo " Caricamento dati DAI completato con successo!"
echo "=========================================================="
echo "Accesso alla Dashboard: http://localhost:3000"
echo "Credenziali di accesso:"
echo "  • CEO (globale 5 sedi, sola lettura): buby@buby.it / buby12345"
echo "  • Admin (gestione 5 sedi):             admin@buby.it / admin12345"
echo "  • Operatore Torino Lingotto:           operatore.lingotto@buby.it / operatore12345"
echo "  • Operatore Alba:                      operatore.alba@buby.it / operatore12345"
echo "  • Operatore Bardonecchia:              operatore.bardonecchia@buby.it / operatore12345"
echo "  • Operatore Stresa:                    operatore.stresa@buby.it / operatore12345"
echo "  • Operatore Casale Monferrato:         operatore.casale-monferrato@buby.it / operatore12345"
echo "Documentazione API: http://localhost:8000/docs"
echo "=========================================================="
