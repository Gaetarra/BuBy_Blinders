#!/bin/sh
# Ruolo di replication per la replica in sola lettura (Sprint 1 roadmap scalabilità).
# Eseguito solo alla prima inizializzazione del volume pgdata; su volumi già
# esistenti va eseguito a mano:
#   docker compose exec db sh /docker-entrypoint-initdb.d/11-ruolo-replica.sh
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -c "DO \$\$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'replicator') THEN
          CREATE ROLE replicator LOGIN REPLICATION PASSWORD '${POSTGRES_PASSWORD}';
        END IF;
      END \$\$;"

# Consenti le connections di replication dalle altre istanze Docker (db-replica)
HBA_FILE=$(psql -t -A --username "$POSTGRES_USER" --dbname postgres -c "SHOW hba_file")
if ! grep -q "^host replication all all" "$HBA_FILE"; then
  echo "host replication all all scram-sha-256" >> "$HBA_FILE"
  psql --username "$POSTGRES_USER" --dbname postgres -c "SELECT pg_reload_conf()" > /dev/null
fi