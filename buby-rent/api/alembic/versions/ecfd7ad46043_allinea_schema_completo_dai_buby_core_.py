"""allinea schema completo DAI (buby_core.sql)

Revision ID: ecfd7ad46043
Revises: 0006
Create Date: 2026-12-10 14:10:15.848079

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'ecfd7ad46043'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Nuove tabelle
    op.create_table(
        'extra_servizi',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=60), nullable=False),
        sa.Column('attivo', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_extra_servizi'),
        sa.UniqueConstraint('nome', name='uq_extra_servizi_nome'),
    )
    op.create_table(
        'prenotazione_extra',
        sa.Column('prenotazione_id', sa.Integer(), nullable=False),
        sa.Column('extra_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['extra_id'], ['extra_servizi.id'], name='fk_prenotazione_extra_extra_id'),
        sa.ForeignKeyConstraint(['prenotazione_id'], ['prenotazioni.id'], ondelete='CASCADE', name='fk_prenotazione_extra_prenotazione_id'),
        sa.PrimaryKeyConstraint('prenotazione_id', 'extra_id', name='pk_prenotazione_extra'),
        sa.UniqueConstraint('prenotazione_id', 'extra_id', name='uq_prenotazione_extra'),
    )
    op.create_index('ix_prenotazione_extra_extra', 'prenotazione_extra', ['extra_id'], unique=False)

    op.create_index('ix_access_log_utente_data', 'access_log', ['utente_id', 'creato_il'], unique=False)
    op.create_index('ix_classif_categoria', 'classificazioni_segnalazione', ['categoria_prevista', 'urgenza_prevista'], unique=False)

    # 2. clienti
    op.add_column('clienti', sa.Column('codice_esterno', sa.String(length=20), nullable=True))
    op.add_column('clienti', sa.Column('telefono', sa.Text(), nullable=True))
    op.add_column('clienti', sa.Column('piva', sa.Text(), nullable=True))
    op.add_column('clienti', sa.Column('comune_residenza', sa.String(length=100), nullable=True))
    op.create_unique_constraint('uq_clienti_codice_esterno', 'clienti', ['codice_esterno'])

    # 3. comunicazioni_interne
    op.add_column('comunicazioni_interne', sa.Column('codice_esterno', sa.String(length=20), nullable=True))
    op.add_column('comunicazioni_interne', sa.Column('prenotazione_id', sa.Integer(), nullable=True))
    op.alter_column('comunicazioni_interne', 'creato_il', existing_type=postgresql.TIMESTAMP(), nullable=True)
    op.create_index('ix_comunicazioni_assegnato', 'comunicazioni_interne', ['assegnato_a_id'], unique=False)
    op.create_index(op.f('ix_comunicazioni_interne_prenotazione_id'), 'comunicazioni_interne', ['prenotazione_id'], unique=False)
    op.create_index('ix_comunicazioni_sede_stato', 'comunicazioni_interne', ['sede_id', 'stato'], unique=False)
    op.create_unique_constraint('uq_comunicazioni_interne_codice_esterno', 'comunicazioni_interne', ['codice_esterno'])
    op.create_foreign_key('fk_comunicazioni_interne_prenotazione_id', 'comunicazioni_interne', 'prenotazioni', ['prenotazione_id'], ['id'])

    # 4. ispezioni
    op.add_column('ispezioni', sa.Column('foto_id', sa.Integer(), nullable=True))
    op.create_index('ix_ispezioni_foto', 'ispezioni', ['foto_id'], unique=False)
    op.create_unique_constraint('uq_ispezioni_fase', 'ispezioni', ['prenotazione_id', 'fase'])
    op.create_foreign_key('fk_ispezioni_foto_id', 'ispezioni', 'foto', ['foto_id'], ['id'])
    op.drop_column('ispezioni', 'foto_url')

    # 5. manutenzioni
    op.add_column('manutenzioni', sa.Column('codice_esterno', sa.String(length=20), nullable=True))
    op.add_column('manutenzioni', sa.Column('prenotazione_origine_id', sa.Integer(), nullable=True))
    op.add_column('manutenzioni', sa.Column('tipo_intervento', sa.String(length=50), nullable=True))
    op.add_column('manutenzioni', sa.Column('officina', sa.String(length=100), nullable=True))
    op.add_column('manutenzioni', sa.Column('km_veicolo', sa.Integer(), nullable=True))
    op.add_column('manutenzioni', sa.Column('costo_eur', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('manutenzioni', sa.Column('addebitato_cliente', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.create_index(op.f('ix_manutenzioni_prenotazione_origine_id'), 'manutenzioni', ['prenotazione_origine_id'], unique=False)
    op.create_index('ix_manutenzioni_tipo', 'manutenzioni', ['tipo_intervento'], unique=False)
    op.create_index('ix_manutenzioni_veicolo_inizio', 'manutenzioni', ['veicolo_id', 'inizio'], unique=False)
    op.create_unique_constraint('uq_manutenzioni_codice_esterno', 'manutenzioni', ['codice_esterno'])
    op.create_foreign_key('fk_manutenzioni_prenotazione_origine_id', 'manutenzioni', 'prenotazioni', ['prenotazione_origine_id'], ['id'])

    # 6. prenotazioni
    op.add_column('prenotazioni', sa.Column('codice_esterno', sa.String(length=20), nullable=True))
    op.add_column('prenotazioni', sa.Column('sede_ritiro_id', sa.Integer(), nullable=True))
    op.add_column('prenotazioni', sa.Column('sede_riconsegna_id', sa.Integer(), nullable=True))
    op.add_column('prenotazioni', sa.Column('canale', sa.String(length=20), nullable=True))
    op.add_column('prenotazioni', sa.Column('formula_tariffa', sa.String(length=30), nullable=True))
    op.add_column('prenotazioni', sa.Column('creata_il', sa.DateTime(), nullable=True))
    op.add_column('prenotazioni', sa.Column('riconsegna_effettiva_il', sa.DateTime(), nullable=True))
    op.add_column('prenotazioni', sa.Column('no_show', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('prenotazioni', sa.Column('tariffa_base_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('extra_km_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('extra_servizi_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('penale_ritardo_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('sconto_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('importo_totale_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('cauzione_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False))
    op.add_column('prenotazioni', sa.Column('metodo_pagamento', sa.String(length=30), nullable=True))
    op.add_column('prenotazioni', sa.Column('valutazione_cliente', sa.Integer(), nullable=True))
    op.add_column('prenotazioni', sa.Column('danni_segnalati', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('prenotazioni', sa.Column('note_operatore', sa.String(length=500), nullable=True))

    op.execute("""
        UPDATE prenotazioni p
        SET sede_ritiro_id = v.sede_id, sede_riconsegna_id = v.sede_id
        FROM veicoli v
        WHERE p.veicolo_id = v.id AND p.sede_ritiro_id IS NULL
    """)

    op.alter_column('prenotazioni', 'sede_ritiro_id', existing_type=sa.Integer(), nullable=False)
    op.alter_column('prenotazioni', 'sede_riconsegna_id', existing_type=sa.Integer(), nullable=False)

    # Popola canale per righe esistenti
    op.execute("UPDATE prenotazioni SET canale = 'web' WHERE canale IS NULL")
    op.alter_column('prenotazioni', 'canale', existing_type=sa.String(length=20), nullable=False, server_default='web')

    op.create_index('ix_prenotazioni_attive', 'prenotazioni', ['veicolo_id', 'inizio', 'fine'], unique=False, postgresql_where=sa.text("stato IN ('richiesta', 'confermata', 'in_corso')"))
    op.create_index('ix_prenotazioni_cliente', 'prenotazioni', ['cliente_id'], unique=False)
    op.create_index('ix_prenotazioni_sede_ritiro', 'prenotazioni', ['sede_ritiro_id', 'inizio'], unique=False)
    op.create_index('ix_prenotazioni_veicolo_periodo', 'prenotazioni', ['veicolo_id', 'inizio', 'fine'], unique=False)
    op.create_unique_constraint('uq_prenotazioni_codice_esterno', 'prenotazioni', ['codice_esterno'])
    op.create_foreign_key('fk_prenotazioni_sede_riconsegna_id', 'prenotazioni', 'sedi', ['sede_riconsegna_id'], ['id'])
    op.create_foreign_key('fk_prenotazioni_sede_ritiro_id', 'prenotazioni', 'sedi', ['sede_ritiro_id'], ['id'])

    op.drop_column('prenotazioni', 'km_illimitati')
    op.drop_column('prenotazioni', 'assistenza_stradale')

    op.create_index('ix_prev_domanda_sede_settimana', 'previsioni_domanda', ['sede_id', 'tipo_veicolo', 'settimana_inizio'], unique=False)

    # 7. sedi
    op.add_column('sedi', sa.Column('codice', sa.String(length=10), nullable=True))
    op.add_column('sedi', sa.Column('provincia', sa.String(length=2), nullable=True))
    op.add_column('sedi', sa.Column('cap', sa.String(length=5), nullable=True))
    op.add_column('sedi', sa.Column('territorio', sa.String(length=50), nullable=True))
    op.add_column('sedi', sa.Column('altitudine_slm_m', sa.Integer(), nullable=True))
    op.add_column('sedi', sa.Column('indirizzo', sa.String(length=200), nullable=True))
    op.add_column('sedi', sa.Column('latitudine', sa.Numeric(precision=9, scale=6), nullable=True))
    op.add_column('sedi', sa.Column('longitudine', sa.Numeric(precision=9, scale=6), nullable=True))

    op.execute("UPDATE sedi SET codice = 'TOR' WHERE nome = 'Torino Lingotto'")
    op.execute("UPDATE sedi SET codice = 'ALB' WHERE nome = 'Alba'")
    op.execute("UPDATE sedi SET codice = 'BAR' WHERE nome = 'Bardonecchia'")
    op.execute("UPDATE sedi SET codice = 'STR' WHERE nome = 'Stresa'")
    op.execute("UPDATE sedi SET codice = 'CAS' WHERE nome = 'Casale Monferrato'")

    op.alter_column('sedi', 'codice', existing_type=sa.String(length=10), nullable=False)
    op.create_unique_constraint('uq_sedi_codice', 'sedi', ['codice'])

    # 8. segnalazioni
    op.add_column('segnalazioni', sa.Column('codice_esterno', sa.String(length=20), nullable=True))
    op.add_column('segnalazioni', sa.Column('prenotazione_id', sa.Integer(), nullable=True))
    op.add_column('segnalazioni', sa.Column('canale', sa.String(length=30), nullable=True))
    op.add_column('segnalazioni', sa.Column('oggetto', sa.String(length=200), nullable=True))
    op.alter_column('segnalazioni', 'veicolo_id', existing_type=sa.INTEGER(), nullable=True)
    op.alter_column('segnalazioni', 'testo', existing_type=sa.VARCHAR(length=1000), type_=sa.String(length=2000), existing_nullable=False)
    op.alter_column('segnalazioni', 'creato_il', existing_type=postgresql.TIMESTAMP(), nullable=True)
    op.create_index('ix_segnalazioni_cliente', 'segnalazioni', ['cliente_id'], unique=False)
    op.create_index('ix_segnalazioni_prenotazione', 'segnalazioni', ['prenotazione_id'], unique=False)
    op.create_index(op.f('ix_segnalazioni_prenotazione_id'), 'segnalazioni', ['prenotazione_id'], unique=False)
    op.create_index('ix_segnalazioni_veicolo', 'segnalazioni', ['veicolo_id'], unique=False)
    op.create_unique_constraint('uq_segnalazioni_codice_esterno', 'segnalazioni', ['codice_esterno'])
    op.create_foreign_key('fk_segnalazioni_prenotazione_id', 'segnalazioni', 'prenotazioni', ['prenotazione_id'], ['id'])

    # 9. tariffe
    op.add_column('tariffe', sa.Column('tariffa_giorno_eur', sa.Numeric(precision=8, scale=2), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('tariffa_weekend_2gg_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('tariffa_settimana_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('tariffa_mezza_giornata_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('km_inclusi_giorno', sa.Integer(), nullable=True))
    op.add_column('tariffe', sa.Column('costo_extra_km_eur', sa.Numeric(precision=5, scale=2), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('cauzione_eur', sa.Numeric(precision=8, scale=2), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('franchigia_danni_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('franchigia_furto_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('coeff_bassa_stagione', sa.Numeric(precision=4, scale=2), server_default='1.00', nullable=False))
    op.add_column('tariffe', sa.Column('coeff_alta_stagione', sa.Numeric(precision=4, scale=2), server_default='1.00', nullable=False))
    op.add_column('tariffe', sa.Column('mesi_alta_stagione', sa.String(length=50), nullable=True))
    op.add_column('tariffe', sa.Column('mesi_bassa_stagione', sa.String(length=50), nullable=True))
    op.add_column('tariffe', sa.Column('sconto_durata_3gg_pct', sa.Integer(), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('sconto_azienda_pct', sa.Integer(), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('sconto_max_promo_pct', sa.Integer(), server_default='0', nullable=False))
    op.add_column('tariffe', sa.Column('sconto_cumulabile', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('tariffe', sa.Column('supplemento_one_way_eur', sa.Numeric(precision=8, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('tolleranza_ritardo_min', sa.Integer(), nullable=True))
    op.add_column('tariffe', sa.Column('penale_ritardo_ora_eur', sa.Numeric(precision=6, scale=2), nullable=True))
    op.add_column('tariffe', sa.Column('aliquota_iva_pct', sa.Numeric(precision=4, scale=2), server_default='22', nullable=False))
    op.add_column('tariffe', sa.Column('iva_inclusa', sa.Boolean(), server_default=sa.text('true'), nullable=False))
    op.alter_column('tariffe', 'codice_tariffa', existing_type=sa.VARCHAR(length=20), type_=sa.String(length=5), existing_nullable=False)
    op.alter_column('tariffe', 'categoria_tariffaria', existing_type=sa.VARCHAR(length=100), type_=sa.String(length=60), existing_nullable=False)

    op.create_index('ix_trasferimenti_veicolo', 'trasferimenti', ['veicolo_id'], unique=False)

    # 10. utenti
    op.create_unique_constraint('uq_utenti_cliente_id', 'utenti', ['cliente_id'])

    # 11. veicoli
    op.add_column('veicoli', sa.Column('tariffa_id', sa.Integer(), nullable=True))
    op.add_column('veicoli', sa.Column('codice_veicolo', sa.String(length=20), nullable=True))
    op.add_column('veicoli', sa.Column('codice_asset', sa.String(length=20), nullable=True))
    op.add_column('veicoli', sa.Column('marca', sa.String(length=50), nullable=True))
    op.add_column('veicoli', sa.Column('modello', sa.String(length=80), nullable=True))
    op.add_column('veicoli', sa.Column('tipologia', sa.String(length=40), nullable=True))
    op.add_column('veicoli', sa.Column('alimentazione', sa.String(length=40), nullable=True))
    op.add_column('veicoli', sa.Column('posti', sa.Integer(), nullable=True))
    op.add_column('veicoli', sa.Column('anno_immatricolazione', sa.Integer(), nullable=True))
    op.add_column('veicoli', sa.Column('km_iniziali', sa.Integer(), server_default='0', nullable=False))

    op.create_index('ix_veicoli_sede_stato', 'veicoli', ['sede_id', 'stato'], unique=False)
    op.create_index('ix_veicoli_tariffa', 'veicoli', ['tariffa_id'], unique=False)
    op.create_unique_constraint('uq_veicoli_codice_asset', 'veicoli', ['codice_asset'])
    op.create_unique_constraint('uq_veicoli_codice_veicolo', 'veicoli', ['codice_veicolo'])
    op.create_foreign_key('fk_veicoli_tariffa_id', 'veicoli', 'tariffe', ['tariffa_id'], ['id'])

    op.execute("""
        UPDATE veicoli v
        SET tariffa_id = t.id
        FROM tariffe t
        WHERE v.codice_tariffa IS NOT NULL
          AND v.codice_tariffa = t.codice_tariffa
          AND v.tariffa_id IS NULL
    """)

    op.drop_column('veicoli', 'codice_tariffa')


def downgrade() -> None:
    op.add_column('veicoli', sa.Column('codice_tariffa', sa.VARCHAR(length=20), autoincrement=False, nullable=True))
    op.drop_constraint('fk_veicoli_tariffa_id', 'veicoli', type_='foreignkey')
    op.drop_constraint('uq_veicoli_codice_veicolo', 'veicoli', type_='unique')
    op.drop_constraint('uq_veicoli_codice_asset', 'veicoli', type_='unique')
    op.drop_index('ix_veicoli_tariffa', table_name='veicoli')
    op.drop_index('ix_veicoli_sede_stato', table_name='veicoli')
    op.drop_column('veicoli', 'km_iniziali')
    op.drop_column('veicoli', 'anno_immatricolazione')
    op.drop_column('veicoli', 'posti')
    op.drop_column('veicoli', 'alimentazione')
    op.drop_column('veicoli', 'tipologia')
    op.drop_column('veicoli', 'modello')
    op.drop_column('veicoli', 'marca')
    op.drop_column('veicoli', 'codice_asset')
    op.drop_column('veicoli', 'codice_veicolo')
    op.drop_column('veicoli', 'tariffa_id')

    op.drop_constraint('uq_utenti_cliente_id', 'utenti', type_='unique')

    op.alter_column('tariffe', 'categoria_tariffaria', existing_type=sa.String(length=60), type_=sa.VARCHAR(length=100), existing_nullable=False)
    op.alter_column('tariffe', 'codice_tariffa', existing_type=sa.String(length=5), type_=sa.VARCHAR(length=20), existing_nullable=False)
    op.drop_column('tariffe', 'iva_inclusa')
    op.drop_column('tariffe', 'aliquota_iva_pct')
    op.drop_column('tariffe', 'penale_ritardo_ora_eur')
    op.drop_column('tariffe', 'tolleranza_ritardo_min')
    op.drop_column('tariffe', 'supplemento_one_way_eur')
    op.drop_column('tariffe', 'sconto_cumulabile')
    op.drop_column('tariffe', 'sconto_max_promo_pct')
    op.drop_column('tariffe', 'sconto_azienda_pct')
    op.drop_column('tariffe', 'sconto_durata_3gg_pct')
    op.drop_column('tariffe', 'mesi_bassa_stagione')
    op.drop_column('tariffe', 'mesi_alta_stagione')
    op.drop_column('tariffe', 'coeff_alta_stagione')
    op.drop_column('tariffe', 'coeff_bassa_stagione')
    op.drop_column('tariffe', 'franchigia_furto_eur')
    op.drop_column('tariffe', 'franchigia_danni_eur')
    op.drop_column('tariffe', 'cauzione_eur')
    op.drop_column('tariffe', 'costo_extra_km_eur')
    op.drop_column('tariffe', 'km_inclusi_giorno')
    op.drop_column('tariffe', 'tariffa_mezza_giornata_eur')
    op.drop_column('tariffe', 'tariffa_settimana_eur')
    op.drop_column('tariffe', 'tariffa_weekend_2gg_eur')
    op.drop_column('tariffe', 'tariffa_giorno_eur')

    op.drop_constraint('fk_segnalazioni_prenotazione_id', 'segnalazioni', type_='foreignkey')
    op.drop_constraint('uq_segnalazioni_codice_esterno', 'segnalazioni', type_='unique')
    op.drop_index('ix_segnalazioni_veicolo', table_name='segnalazioni')
    op.drop_index(op.f('ix_segnalazioni_prenotazione_id'), table_name='segnalazioni')
    op.drop_index('ix_segnalazioni_prenotazione', table_name='segnalazioni')
    op.drop_index('ix_segnalazioni_cliente', table_name='segnalazioni')
    op.alter_column('segnalazioni', 'creato_il', existing_type=postgresql.TIMESTAMP(), nullable=False)
    op.alter_column('segnalazioni', 'testo', existing_type=sa.String(length=2000), type_=sa.VARCHAR(length=1000), existing_nullable=False)
    op.alter_column('segnalazioni', 'veicolo_id', existing_type=sa.INTEGER(), nullable=False)
    op.drop_column('segnalazioni', 'oggetto')
    op.drop_column('segnalazioni', 'canale')
    op.drop_column('segnalazioni', 'prenotazione_id')
    op.drop_column('segnalazioni', 'codice_esterno')

    op.drop_constraint('uq_sedi_codice', 'sedi', type_='unique')
    op.drop_column('sedi', 'longitudine')
    op.drop_column('sedi', 'latitudine')
    op.drop_column('sedi', 'indirizzo')
    op.drop_column('sedi', 'altitudine_slm_m')
    op.drop_column('sedi', 'territorio')
    op.drop_column('sedi', 'cap')
    op.drop_column('sedi', 'provincia')
    op.drop_column('sedi', 'codice')

    op.drop_index('ix_prev_domanda_sede_settimana', table_name='previsioni_domanda')

    op.add_column('prenotazioni', sa.Column('assistenza_stradale', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
    op.add_column('prenotazioni', sa.Column('km_illimitati', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
    op.drop_constraint('fk_prenotazioni_sede_ritiro_id', 'prenotazioni', type_='foreignkey')
    op.drop_constraint('fk_prenotazioni_sede_riconsegna_id', 'prenotazioni', type_='foreignkey')
    op.drop_constraint('uq_prenotazioni_codice_esterno', 'prenotazioni', type_='unique')
    op.drop_index('ix_prenotazioni_veicolo_periodo', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_sede_ritiro', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_cliente', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_attive', table_name='prenotazioni', postgresql_where=sa.text("stato IN ('richiesta', 'confermata', 'in_corso')"))
    op.drop_column('prenotazioni', 'note_operatore')
    op.drop_column('prenotazioni', 'danni_segnalati')
    op.drop_column('prenotazioni', 'valutazione_cliente')
    op.drop_column('prenotazioni', 'metodo_pagamento')
    op.drop_column('prenotazioni', 'cauzione_eur')
    op.drop_column('prenotazioni', 'importo_totale_eur')
    op.drop_column('prenotazioni', 'sconto_eur')
    op.drop_column('prenotazioni', 'penale_ritardo_eur')
    op.drop_column('prenotazioni', 'extra_servizi_eur')
    op.drop_column('prenotazioni', 'extra_km_eur')
    op.drop_column('prenotazioni', 'tariffa_base_eur')
    op.drop_column('prenotazioni', 'no_show')
    op.drop_column('prenotazioni', 'riconsegna_effettiva_il')
    op.drop_column('prenotazioni', 'creata_il')
    op.drop_column('prenotazioni', 'formula_tariffa')
    op.drop_column('prenotazioni', 'canale')
    op.drop_column('prenotazioni', 'sede_riconsegna_id')
    op.drop_column('prenotazioni', 'sede_ritiro_id')
    op.drop_column('prenotazioni', 'codice_esterno')

    op.drop_constraint('fk_manutenzioni_prenotazione_origine_id', 'manutenzioni', type_='foreignkey')
    op.drop_constraint('uq_manutenzioni_codice_esterno', 'manutenzioni', type_='unique')
    op.drop_index('ix_manutenzioni_veicolo_inizio', table_name='manutenzioni')
    op.drop_index('ix_manutenzioni_tipo', table_name='manutenzioni')
    op.drop_index(op.f('ix_manutenzioni_prenotazione_origine_id'), table_name='manutenzioni')
    op.drop_column('manutenzioni', 'addebitato_cliente')
    op.drop_column('manutenzioni', 'costo_eur')
    op.drop_column('manutenzioni', 'km_veicolo')
    op.drop_column('manutenzioni', 'officina')
    op.drop_column('manutenzioni', 'tipo_intervento')
    op.drop_column('manutenzioni', 'prenotazione_origine_id')
    op.drop_column('manutenzioni', 'codice_esterno')

    op.add_column('ispezioni', sa.Column('foto_url', sa.VARCHAR(length=255), autoincrement=False, nullable=True))
    op.drop_constraint('fk_ispezioni_foto_id', 'ispezioni', type_='foreignkey')
    op.drop_constraint('uq_ispezioni_fase', 'ispezioni', type_='unique')
    op.drop_index('ix_ispezioni_foto', table_name='ispezioni')
    op.drop_column('ispezioni', 'foto_id')

    op.drop_constraint('fk_comunicazioni_interne_prenotazione_id', 'comunicazioni_interne', type_='foreignkey')
    op.drop_constraint('uq_comunicazioni_interne_codice_esterno', 'comunicazioni_interne', type_='unique')
    op.drop_index('ix_comunicazioni_sede_stato', table_name='comunicazioni_interne')
    op.drop_index(op.f('ix_comunicazioni_interne_prenotazione_id'), table_name='comunicazioni_interne')
    op.drop_index('ix_comunicazioni_assegnato', table_name='comunicazioni_interne')
    op.alter_column('comunicazioni_interne', 'creato_il', existing_type=postgresql.TIMESTAMP(), nullable=False)
    op.drop_column('comunicazioni_interne', 'prenotazione_id')
    op.drop_column('comunicazioni_interne', 'codice_esterno')

    op.drop_constraint('uq_clienti_codice_esterno', 'clienti', type_='unique')
    op.drop_column('clienti', 'comune_residenza')
    op.drop_column('clienti', 'piva')
    op.drop_column('clienti', 'telefono')
    op.drop_column('clienti', 'codice_esterno')

    op.drop_index('ix_classif_categoria', table_name='classificazioni_segnalazione')
    op.drop_index('ix_access_log_utente_data', table_name='access_log')
    op.drop_index('ix_prenotazione_extra_extra', table_name='prenotazione_extra')
    op.drop_table('prenotazione_extra')
    op.drop_table('extra_servizi')