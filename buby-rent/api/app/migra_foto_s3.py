"""Migrazione one-off: carica le foto già presenti su disco in MinIO/R2.

Uso (dopo aver configurato S3_* e avviato il bucket):
    docker compose exec api python -m app.migra_foto_s3

Idempotente: salta gli oggetti già presenti nel bucket e le righe il cui file
non esiste più su disco (la retention le ripulisce come orfane).
"""

import argparse
import sys

from sqlalchemy import select

from .database import SessionLocal
from .models import Foto
from .services import storage, uploads


def main() -> None:
    parser = argparse.ArgumentParser(description="Carica le foto da disco al bucket S3")
    parser.add_argument("--verifica", action="store_true", help="non carica, elenca solo cosa farebbe")
    args = parser.parse_args()

    if not storage.s3_configured():
        print("S3_* non configurato: nulla da fare (backend filesystem).")
        sys.exit(0)

    caricati = saltati = mancanti = 0
    with SessionLocal() as db:
        for foto in db.scalars(select(Foto)):
            if storage.oggetto_esiste(foto.nome_file):
                saltati += 1
                continue
            percorso = uploads.percorso_foto(foto.nome_file)
            if percorso is None:
                mancanti += 1
                print(f"mancante su disco: {foto.nome_file}")
                continue
            if args.verifica:
                caricati += 1
                continue
            with percorso.open("rb") as fonte:
                storage.salva_oggetto(
                    foto.nome_file, fonte, foto.mime_type or "application/octet-stream"
                )
            caricati += 1

    print(f"caricati: {caricati} · già presenti: {saltati} · file mancanti: {mancanti}")
    sys.exit(0)


if __name__ == "__main__":
    main()