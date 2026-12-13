"""allinea schema completo DAI (buby_core.sql)

Revision ID: ecfd7ad46043
Revises: 0006
Create Date: 2026-12-10 14:10:15.848079

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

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
    with op.batch_alter_table('clienti') as batch_op:
        batch_op.add_column(sa.Column('codice_esterno', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('telefono', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('piva', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('comune_residenza', sa.String(length=100), nullable=True))
        batch_op.create_unique_constraint('uq_clienti_codice_esterno', ['codice_esterno'])

    # 3. comunicazioni_interne
    with op.batch_alter_table('comunicazioni_interne') as batch_op:
        batch_op.add_column(sa.Column('codice_esterno', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('prenotazione_id', sa.Integer(), nullable=True))
        batch_op.alter_column('creato_il', existing_type=sa.DateTime(), nullable=True)
        batch_op.create_unique_constraint('uq_comunicazioni_interne_codice_esterno', ['codice_esterno'])
        batch_op.create_foreign_key('fk_comunicazioni_interne_prenotazione_id', 'prenotazioni', ['prenotazione_id'], ['id'])
    op.create_index('ix_comunicazioni_assegnato', 'comunicazioni_interne', ['assegnato_a_id'], unique=False)
    op.create_index(op.f('ix_comunicazioni_interne_prenotazione_id'), 'comunicazioni_interne', ['prenotazione_id'], unique=False)
    op.create_index('ix_comunicazioni_sede_stato', 'comunicazioni_interne', ['sede_id', 'stato'], unique=False)

    # 4. ispezioni
    with op.batch_alter_table('ispezioni') as batch_op:
        batch_op.add_column(sa.Column('foto_id', sa.Integer(), nullable=True))
        batch_op.create_unique_constraint('uq_ispezioni_fase', ['prenotazione_id', 'fase'])
        batch_op.create_foreign_key('fk_ispezioni_foto_id', 'foto', ['foto_id'], ['id'])
        batch_op.drop_column('foto_url')
    op.create_index('ix_ispezioni_foto', 'ispezioni', ['foto_id'], unique=False)

    # 5. manutenzioni
    with op.batch_alter_table('manutenzioni') as batch_op:
        batch_op.add_column(sa.Column('codice_esterno', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('prenotazione_origine_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('tipo_intervento', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('officina', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('km_veicolo', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('costo_eur', sa.Numeric(precision=10, scale=2), nullable=True))
        batch_op.add_column(sa.Column('addebitato_cliente', sa.Boolean(), server_default=sa.text('false'), nullable=False))
        batch_op.create_unique_constraint('uq_manutenzioni_codice_esterno', ['codice_esterno'])
        batch_op.create_foreign_key('fk_manutenzioni_prenotazione_origine_id', 'prenotazioni', ['prenotazione_origine_id'], ['id'])
    op.create_index(op.f('ix_manutenzioni_prenotazione_origine_id'), 'manutenzioni', ['prenotazione_origine_id'], unique=False)
    op.create_index('ix_manutenzioni_tipo', 'manutenzioni', ['tipo_intervento'], unique=False)
    op.create_index('ix_manutenzioni_veicolo_inizio', 'manutenzioni', ['veicolo_id', 'inizio'], unique=False)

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
        UPDATE prenotazioni
        SET sede_ritiro_id = (SELECT sede_id FROM veicoli WHERE veicoli.id = prenotazioni.veicolo_id),
            sede_riconsegna_id = (SELECT sede_id FROM veicoli WHERE veicoli.id = prenotazioni.veicolo_id)
        WHERE sede_ritiro_id IS NULL
    """)

    with op.batch_alter_table('prenotazioni') as batch_op:
        batch_op.alter_column('sede_ritiro_id', existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column('sede_riconsegna_id', existing_type=sa.Integer(), nullable=False)

    # Popola canale per righe esistenti
    op.execute("UPDATE prenotazioni SET canale = 'web' WHERE canale IS NULL")
    with op.batch_alter_table('prenotazioni') as batch_op:
        batch_op.alter_column('canale', existing_type=sa.String(length=20), nullable=False, server_default='web')

    with op.batch_alter_table('prenotazioni') as batch_op:
        batch_op.create_unique_constraint('uq_prenotazioni_codice_esterno', ['codice_esterno'])
        batch_op.create_foreign_key('fk_prenotazioni_sede_riconsegna_id', 'sedi', ['sede_riconsegna_id'], ['id'])
        batch_op.create_foreign_key('fk_prenotazioni_sede_ritiro_id', 'sedi', ['sede_ritiro_id'], ['id'])
        batch_op.drop_column('km_illimitati')
        batch_op.drop_column('assistenza_stradale')
    op.create_index('ix_prenotazioni_attive', 'prenotazioni', ['veicolo_id', 'inizio', 'fine'], unique=False, postgresql_where=sa.text("stato IN ('richiesta', 'confermata', 'in_corso')"))
    op.create_index('ix_prenotazioni_cliente', 'prenotazioni', ['cliente_id'], unique=False)
    op.create_index('ix_prenotazioni_sede_ritiro', 'prenotazioni', ['sede_ritiro_id', 'inizio'], unique=False)
    op.create_index('ix_prenotazioni_veicolo_periodo', 'prenotazioni', ['veicolo_id', 'inizio', 'fine'], unique=False)

    op.create_index('ix_prev_domanda_sede_settimana', 'previsioni_domanda', ['sede_id', 'tipo_veicolo', 'settimana_inizio'], unique=False)

    # 7. sedi
    with op.batch_alter_table('sedi') as batch_op:
        batch_op.add_column(sa.Column('codice', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('provincia', sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column('cap', sa.String(length=5), nullable=True))
        batch_op.add_column(sa.Column('territorio', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('altitudine_slm_m', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('indirizzo', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('latitudine', sa.Numeric(precision=9, scale=6), nullable=True))
        batch_op.add_column(sa.Column('longitudine', sa.Numeric(precision=9, scale=6), nullable=True))

    op.execute("UPDATE sedi SET codice = 'TOR' WHERE nome = 'Torino Lingotto'")
    op.execute("UPDATE sedi SET codice = 'ALB' WHERE nome = 'Alba'")
    op.execute("UPDATE sedi SET codice = 'BAR' WHERE nome = 'Bardonecchia'")
    op.execute("UPDATE sedi SET codice = 'STR' WHERE nome = 'Stresa'")
    op.execute("UPDATE sedi SET codice = 'CAS' WHERE nome = 'Casale Monferrato'")

    with op.batch_alter_table('sedi') as batch_op:
        batch_op.alter_column('codice', existing_type=sa.String(length=10), nullable=False)
        batch_op.create_unique_constraint('uq_sedi_codice', ['codice'])

    # 8. segnalazioni
    with op.batch_alter_table('segnalazioni') as batch_op:
        batch_op.add_column(sa.Column('codice_esterno', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('prenotazione_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('canale', sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column('oggetto', sa.String(length=200), nullable=True))
        batch_op.alter_column('veicolo_id', existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column('testo', existing_type=sa.String(length=1000), type_=sa.String(length=2000), existing_nullable=False)
        batch_op.alter_column('creato_il', existing_type=sa.DateTime(), nullable=True)
        batch_op.create_unique_constraint('uq_segnalazioni_codice_esterno', ['codice_esterno'])
        batch_op.create_foreign_key('fk_segnalazioni_prenotazione_id', 'prenotazioni', ['prenotazione_id'], ['id'])
    op.create_index('ix_segnalazioni_cliente', 'segnalazioni', ['cliente_id'], unique=False)
    op.create_index('ix_segnalazioni_prenotazione', 'segnalazioni', ['prenotazione_id'], unique=False)
    op.create_index(op.f('ix_segnalazioni_prenotazione_id'), 'segnalazioni', ['prenotazione_id'], unique=False)
    op.create_index('ix_segnalazioni_veicolo', 'segnalazioni', ['veicolo_id'], unique=False)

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
    with op.batch_alter_table('tariffe') as batch_op:
        batch_op.alter_column('codice_tariffa', existing_type=sa.String(length=20), type_=sa.String(length=5), existing_nullable=False)
        batch_op.alter_column('categoria_tariffaria', existing_type=sa.String(length=100), type_=sa.String(length=60), existing_nullable=False)

    op.create_index('ix_trasferimenti_veicolo', 'trasferimenti', ['veicolo_id'], unique=False)

    # 10. utenti
    with op.batch_alter_table('utenti') as batch_op:
        batch_op.create_unique_constraint('uq_utenti_cliente_id', ['cliente_id'])

    # 11. veicoli
    with op.batch_alter_table('veicoli') as batch_op:
        batch_op.add_column(sa.Column('tariffa_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('codice_veicolo', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('codice_asset', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('marca', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('modello', sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column('tipologia', sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column('alimentazione', sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column('posti', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('anno_immatricolazione', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('km_iniziali', sa.Integer(), server_default='0', nullable=False))
        batch_op.create_unique_constraint('uq_veicoli_codice_asset', ['codice_asset'])
        batch_op.create_unique_constraint('uq_veicoli_codice_veicolo', ['codice_veicolo'])
        batch_op.create_foreign_key('fk_veicoli_tariffa_id', 'tariffe', ['tariffa_id'], ['id'])

    op.create_index('ix_veicoli_sede_stato', 'veicoli', ['sede_id', 'stato'], unique=False)
    op.create_index('ix_veicoli_tariffa', 'veicoli', ['tariffa_id'], unique=False)

    op.execute("""
        UPDATE veicoli
        SET tariffa_id = (SELECT id FROM tariffe WHERE tariffe.codice_tariffa = veicoli.codice_tariffa)
        WHERE codice_tariffa IS NOT NULL AND tariffa_id IS NULL
    """)

    with op.batch_alter_table('veicoli') as batch_op:
        batch_op.drop_column('codice_tariffa')


def downgrade() -> None:
    op.add_column('veicoli', sa.Column('codice_tariffa', sa.VARCHAR(length=20), autoincrement=False, nullable=True))
    op.drop_index('ix_veicoli_tariffa', table_name='veicoli')
    op.drop_index('ix_veicoli_sede_stato', table_name='veicoli')
    with op.batch_alter_table('veicoli') as batch_op:
        batch_op.drop_constraint('fk_veicoli_tariffa_id', type_='foreignkey')
        batch_op.drop_constraint('uq_veicoli_codice_veicolo', type_='unique')
        batch_op.drop_constraint('uq_veicoli_codice_asset', type_='unique')
        batch_op.drop_column('km_iniziali')
        batch_op.drop_column('anno_immatricolazione')
        batch_op.drop_column('posti')
        batch_op.drop_column('alimentazione')
        batch_op.drop_column('tipologia')
        batch_op.drop_column('modello')
        batch_op.drop_column('marca')
        batch_op.drop_column('codice_asset')
        batch_op.drop_column('codice_veicolo')
        batch_op.drop_column('tariffa_id')

    with op.batch_alter_table('utenti') as batch_op:
        batch_op.drop_constraint('uq_utenti_cliente_id', type_='unique')

    with op.batch_alter_table('tariffe') as batch_op:
        batch_op.alter_column('categoria_tariffaria', existing_type=sa.String(length=60), type_=sa.String(length=100), existing_nullable=False)
        batch_op.alter_column('codice_tariffa', existing_type=sa.String(length=5), type_=sa.String(length=20), existing_nullable=False)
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

    op.drop_index('ix_segnalazioni_veicolo', table_name='segnalazioni')
    op.drop_index(op.f('ix_segnalazioni_prenotazione_id'), table_name='segnalazioni')
    op.drop_index('ix_segnalazioni_prenotazione', table_name='segnalazioni')
    op.drop_index('ix_segnalazioni_cliente', table_name='segnalazioni')
    with op.batch_alter_table('segnalazioni') as batch_op:
        batch_op.drop_constraint('fk_segnalazioni_prenotazione_id', type_='foreignkey')
        batch_op.drop_constraint('uq_segnalazioni_codice_esterno', type_='unique')
        batch_op.alter_column('creato_il', existing_type=sa.DateTime(), nullable=False)
        batch_op.alter_column('testo', existing_type=sa.String(length=2000), type_=sa.String(length=1000), existing_nullable=False)
        batch_op.alter_column('veicolo_id', existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column('oggetto')
        batch_op.drop_column('canale')
        batch_op.drop_column('prenotazione_id')
        batch_op.drop_column('codice_esterno')

    with op.batch_alter_table('sedi') as batch_op:
        batch_op.drop_constraint('uq_sedi_codice', type_='unique')
        batch_op.drop_column('longitudine')
        batch_op.drop_column('latitudine')
        batch_op.drop_column('indirizzo')
        batch_op.drop_column('altitudine_slm_m')
        batch_op.drop_column('territorio')
        batch_op.drop_column('cap')
        batch_op.drop_column('provincia')
        batch_op.drop_column('codice')

    op.drop_index('ix_prev_domanda_sede_settimana', table_name='previsioni_domanda')

    op.add_column('prenotazioni', sa.Column('assistenza_stradale', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
    op.add_column('prenotazioni', sa.Column('km_illimitati', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
    op.drop_index('ix_prenotazioni_veicolo_periodo', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_sede_ritiro', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_cliente', table_name='prenotazioni')
    op.drop_index('ix_prenotazioni_attive', table_name='prenotazioni', postgresql_where=sa.text("stato IN ('richiesta', 'confermata', 'in_corso')"))
    with op.batch_alter_table('prenotazioni') as batch_op:
        batch_op.drop_constraint('fk_prenotazioni_sede_ritiro_id', type_='foreignkey')
        batch_op.drop_constraint('fk_prenotazioni_sede_riconsegna_id', type_='foreignkey')
        batch_op.drop_constraint('uq_prenotazioni_codice_esterno', type_='unique')
        batch_op.drop_column('note_operatore')
        batch_op.drop_column('danni_segnalati')
        batch_op.drop_column('valutazione_cliente')
        batch_op.drop_column('metodo_pagamento')
        batch_op.drop_column('cauzione_eur')
        batch_op.drop_column('importo_totale_eur')
        batch_op.drop_column('sconto_eur')
        batch_op.drop_column('penale_ritardo_eur')
        batch_op.drop_column('extra_servizi_eur')
        batch_op.drop_column('extra_km_eur')
        batch_op.drop_column('tariffa_base_eur')
        batch_op.drop_column('no_show')
        batch_op.drop_column('riconsegna_effettiva_il')
        batch_op.drop_column('creata_il')
        batch_op.drop_column('formula_tariffa')
        batch_op.drop_column('canale')
        batch_op.drop_column('sede_riconsegna_id')
        batch_op.drop_column('sede_ritiro_id')
        batch_op.drop_column('codice_esterno')

    op.drop_index('ix_manutenzioni_veicolo_inizio', table_name='manutenzioni')
    op.drop_index('ix_manutenzioni_tipo', table_name='manutenzioni')
    op.drop_index(op.f('ix_manutenzioni_prenotazione_origine_id'), table_name='manutenzioni')
    with op.batch_alter_table('manutenzioni') as batch_op:
        batch_op.drop_constraint('fk_manutenzioni_prenotazione_origine_id', type_='foreignkey')
        batch_op.drop_constraint('uq_manutenzioni_codice_esterno', type_='unique')
        batch_op.drop_column('addebitato_cliente')
        batch_op.drop_column('costo_eur')
        batch_op.drop_column('km_veicolo')
        batch_op.drop_column('officina')
        batch_op.drop_column('tipo_intervento')
        batch_op.drop_column('prenotazione_origine_id')
        batch_op.drop_column('codice_esterno')

    op.add_column('ispezioni', sa.Column('foto_url', sa.VARCHAR(length=255), autoincrement=False, nullable=True))
    op.drop_index('ix_ispezioni_foto', table_name='ispezioni')
    with op.batch_alter_table('ispezioni') as batch_op:
        batch_op.drop_constraint('fk_ispezioni_foto_id', type_='foreignkey')
        batch_op.drop_constraint('uq_ispezioni_fase', type_='unique')
        batch_op.drop_column('foto_id')

    op.drop_index('ix_comunicazioni_sede_stato', table_name='comunicazioni_interne')
    op.drop_index(op.f('ix_comunicazioni_interne_prenotazione_id'), table_name='comunicazioni_interne')
    op.drop_index('ix_comunicazioni_assegnato', table_name='comunicazioni_interne')
    with op.batch_alter_table('comunicazioni_interne') as batch_op:
        batch_op.drop_constraint('fk_comunicazioni_interne_prenotazione_id', type_='foreignkey')
        batch_op.drop_constraint('uq_comunicazioni_interne_codice_esterno', type_='unique')
        batch_op.alter_column('creato_il', existing_type=sa.DateTime(), nullable=False)
        batch_op.drop_column('prenotazione_id')
        batch_op.drop_column('codice_esterno')

    with op.batch_alter_table('clienti') as batch_op:
        batch_op.drop_constraint('uq_clienti_codice_esterno', type_='unique')
        batch_op.drop_column('comune_residenza')
        batch_op.drop_column('piva')
        batch_op.drop_column('telefono')
        batch_op.drop_column('codice_esterno')

    op.drop_index('ix_classif_categoria', table_name='classificazioni_segnalazione')
    op.drop_index('ix_access_log_utente_data', table_name='access_log')
    op.drop_index('ix_prenotazione_extra_extra', table_name='prenotazione_extra')
    op.drop_table('prenotazione_extra')
    op.drop_table('extra_servizi')