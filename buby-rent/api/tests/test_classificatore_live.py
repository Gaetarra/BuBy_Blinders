"""Test dell'inferenza live del classificatore DAI (TF-IDF+LogReg + RAG k-NN).

Verifica sia le proprietà indipendenti dall'artefatto (scrubber PII, estrazione
targa, sintesi, degradazione controllata se il modello è assente/disabilitato,
regola 7 nessuna azione automatica da testo libero, classificazione anche su
danni al check-out, permessi RBAC), sia l'inferenza reale sull'artefatto
``dai/modelli/classificatore_v1.json.gz`` quando presente nel repository.
"""

from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.services import classificatore as clf_service
from tests.conftest import login


def _trova_modello_repo() -> Path | None:
    candidati = [Path("/dai/modelli/classificatore_v1.json.gz")]
    parents = Path(__file__).resolve().parents
    if len(parents) > 3:
        candidati.append(parents[3] / "dai" / "modelli" / "classificatore_v1.json.gz")
    return next((p for p in candidati if p.is_file()), None)


REPO_MODEL = _trova_modello_repo()


def _scrivi_artefatto_sintetico(percorso: Path) -> Path:
    """Mini artefatto valido per test deterministici anche senza /dai montato."""
    payload = {
        "schema_version": 1,
        "modello_versione": "tfidf_logreg_rag_knn_test",
        "n_train": 3,
        "mappa_categoria_app": {
            "danno_carrozzeria": "danno",
            "guasto_meccanico": "guasto",
            "richiesta_info": "altro",
        },
        "idv_to_targa": {"TOR-01": "GL305PT"},
        "cat": {
            "classes": ["danno_carrozzeria", "guasto_meccanico", "richiesta_info"],
            "intercept": [0.0, 0.0, 0.0],
            "vocab": {"graffio": 0, "motore": 1, "tariffa": 2},
            "idf": [1.0, 1.0, 1.0],
            "coef": [
                [4.0, -1.0, -1.0],
                [-1.0, 4.0, -1.0],
                [-1.0, -1.0, 4.0],
            ],
        },
        "rag": {
            "k": 1,
            "urg_classes": ["bassa", "media", "alta"],
            "urg_labels": [1, 2, 0],
            "vocab": {"gra": 0, "mot": 1, "tar": 2},
            "idf": [1.0, 1.0, 1.0],
            "csc_indptr": [0, 1, 2, 3],
            "csc_indices": [0, 1, 2],
            "csc_data": [1.0, 1.0, 1.0],
        },
    }
    with gzip.open(percorso, "wt", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return percorso


@pytest.fixture(autouse=True)
def _pulisci_cache_classificatore():
    clf_service.reset_cache()
    yield
    clf_service.reset_cache()


def test_rimuovi_pii_depura_identificatori_e_header():
    testo_web = (
        "Nome: Mario Rossi | Email: mario.rossi@example.org | Tel: 3331234567 | "
        "Messaggio: Graffio sulla portiera, CF RSSMRA80A01L219K, IBAN IT60X0542811101000000123456 "
        "e P.IVA IT12345678901, scrivetemi a mario.rossi@example.org."
    )
    pulito = clf_service.rimuovi_pii(testo_web, canale="modulo_web")
    assert "mario.rossi@example.org" not in pulito
    assert "3331234567" not in pulito
    assert "RSSMRA80A01L219K" not in pulito
    assert "IT60X0542811101000000123456" not in pulito
    assert "IT12345678901" not in pulito
    assert "|" not in pulito
    assert "Graffio sulla portiera" in pulito

    chiamata = "trascr. chiamata ore 10:00 (op. luca) - cliente Bianchi: motore in panne"
    assert clf_service.rimuovi_pii(chiamata, canale="telefonata_trascritta") == "motore in panne"


def test_estrai_targa_e_sintesi_estrattiva():
    mappa = {"TOR-01": "GL305PT"}
    assert clf_service.estrai_targa("", "Danno su targa gl 305 pt", mappa) == "GL305PT"
    assert clf_service.estrai_targa("", "Batteria scarica su EB-TOR-001", mappa) == "EB-TOR-001"
    assert clf_service.estrai_targa("", "Controllo mezzo TOR-01", mappa) == "GL305PT"
    assert clf_service.estrai_targa("", "Nessun riferimento al mezzo", mappa) is None

    sintesi = clf_service.sintesi_estrattiva(
        "Buongiorno, il paraurti posteriore ha un graffio profondo. Contattatemi a [EMAIL].",
        "",
    )
    assert sintesi.startswith("Il paraurti posteriore")
    assert len(sintesi) <= 140

    allegato = clf_service.sintesi_estrattiva("vedi allegato", "Danno portiera destra")
    assert allegato == "Danno portiera destra (vedi allegato)"


def test_degradazione_controllata_con_modello_disabilitato_o_assente(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    op_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }

    for valore in ("disabled", str(tmp_path / "inesistente.json.gz")):
        clf_service.reset_cache()
        monkeypatch.setenv("CLASSIFICATORE_MODEL_PATH", valore)
        resp = client.post(
            "/veicoli/1/segnalazioni",
            headers=cliente_headers,
            json={"categoria": "guasto", "testo": "Spia motore accesa in tangenziale"},
        )
        assert resp.status_code == 201, resp.text
        seg_id = resp.json()["id"]
        assert resp.json()["creato_il"] is not None
        assert client.get(f"/analytics/classificazioni/{seg_id}", headers=op_headers).status_code == 404


def test_inferenza_live_con_artefatto_sintetico_e_validazione_umana(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    artefatto = _scrivi_artefatto_sintetico(tmp_path / "mini.json.gz")
    monkeypatch.setenv("CLASSIFICATORE_MODEL_PATH", str(artefatto))
    clf_service.reset_cache()

    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    op_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }

    # Il cliente sceglie "altro" ma scrive di un guasto al motore: il modello propone "guasto"
    # senza sovrascrivere la categoria utente finché un operatore non valida (regola 7).
    creata = client.post(
        "/veicoli/1/segnalazioni",
        headers=cliente_headers,
        json={
            "categoria": "altro",
            "testo": "Il motore si è spento sulla TOR-01, scrivetemi a test@example.org",
        },
    )
    assert creata.status_code == 201, creata.text
    seg = creata.json()
    assert seg["categoria"] == "altro"

    # Il cliente non può leggere né validare le classificazioni ML
    assert client.get(f"/analytics/classificazioni/{seg['id']}", headers=cliente_headers).status_code == 403
    assert (
        client.patch(
            f"/analytics/classificazioni/{seg['id']}/valida",
            headers=cliente_headers,
            json={"categoria_reale": "guasto"},
        ).status_code
        == 403
    )

    # L'operatore della sede vede subito la classificazione pending in dashboard e in /analytics
    cls = client.get(f"/analytics/classificazioni/{seg['id']}", headers=op_headers)
    assert cls.status_code == 200, cls.text
    dati = cls.json()
    assert dati["categoria_prevista"] == "guasto"
    assert dati["urgenza_prevista"] == "alta"
    assert dati["modello_utilizzato"] == "tfidf_logreg_rag_knn_test"
    assert dati["validato_da"] is None
    assert dati["features_estratte"]["categoria_dettagliata"] == "guasto_meccanico"
    assert dati["features_estratte"]["targa_estratta"] == "GL305PT"
    assert "test@example.org" not in dati["features_estratte"]["sintesi"]

    dash = client.get("/dashboard/segnalazioni?solo_pending=true", headers=op_headers)
    assert dash.status_code == 200
    assert [r["id"] for r in dash.json()] == [seg["id"]]
    assert dash.json()[0]["classificazione"]["categoria_prevista"] == "guasto"

    # Solo la validazione umana aggiorna la categoria sulla segnalazione
    val = client.patch(
        f"/analytics/classificazioni/{seg['id']}/valida",
        headers=op_headers,
        json={"categoria_reale": "guasto", "urgenza_reale": "alta"},
    )
    assert val.status_code == 200
    assert client.get("/analytics/classificazioni/pending", headers=op_headers).json() == []


def test_checkout_con_danni_genera_classificazione_live(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    artefatto = _scrivi_artefatto_sintetico(tmp_path / "mini.json.gz")
    monkeypatch.setenv("CLASSIFICATORE_MODEL_PATH", str(artefatto))
    clf_service.reset_cache()

    op_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }
    inizio = (datetime.now(timezone.utc) + timedelta(days=1)).replace(tzinfo=None)
    fine = inizio + timedelta(days=2)

    pren = client.post(
        "/prenotazioni",
        headers=op_headers,
        json={
            "veicolo_id": 1,
            "cliente_id": 1,
            "inizio": inizio.isoformat(),
            "fine": fine.isoformat(),
        },
    )
    assert pren.status_code == 201, pren.text
    pren_id = pren.json()["id"]

    assert client.post(
        f"/prenotazioni/{pren_id}/checkin",
        headers=op_headers,
        json={"fase": "ritiro", "km": 100},
    ).status_code == 200

    assert client.post(
        f"/prenotazioni/{pren_id}/checkout",
        headers=op_headers,
        json={
            "fase": "riconsegna",
            "km": 220,
            "danni_rilevati": True,
            "note": "Graffio profondo paraurti anteriore sinistro",
        },
    ).status_code == 200

    dash = client.get("/dashboard/segnalazioni?solo_pending=true", headers=op_headers)
    assert dash.status_code == 200
    voci = dash.json()
    assert len(voci) == 1
    assert voci[0]["classificazione"]["categoria_prevista"] == "danno"
    assert voci[0]["classificazione"]["features_estratte"]["categoria_dettagliata"] == "danno_carrozzeria"


@pytest.mark.skipif(REPO_MODEL is None, reason="Artefatto DAI non presente in questo ambiente")
def test_modello_dai_reale_classifica_segnalazioni_live(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("CLASSIFICATORE_MODEL_PATH", raising=False)
    clf_service.reset_cache()

    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    op_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }

    casi = [
        (
            "Buongiorno, ho notato un graffio profondo sul paraurti posteriore della GL305PT. "
            "Chiamatemi al 3331234567 o scrivete a mario@example.org.",
            "danno",
            "GL305PT",
        ),
        (
            "Il motore fa un rumore strano e la macchina non parte piu, sono fermo per strada.",
            "guasto",
            None,
        ),
        (
            "Salve, quanti km sono inclusi nella tariffa giornaliera e quanto costano i km extra?",
            "altro",
            None,
        ),
    ]

    for testo, cat_attesa, targa_attesa in casi:
        resp = client.post(
            "/veicoli/1/segnalazioni",
            headers=cliente_headers,
            json={"categoria": "altro", "testo": testo},
        )
        assert resp.status_code == 201, resp.text
        seg_id = resp.json()["id"]

        cls = client.get(f"/analytics/classificazioni/{seg_id}", headers=op_headers)
        assert cls.status_code == 200, cls.text
        dati = cls.json()
        assert dati["categoria_prevista"] == cat_attesa
        assert dati["urgenza_prevista"] in ("bassa", "media", "alta")
        assert 0.0 < dati["confidence_score"] <= 1.0
        assert dati["modello_utilizzato"] == "tfidf_logreg_rag_knn_v1"

        feats = dati["features_estratte"]
        assert feats["categoria_dettagliata"]
        assert feats["sintesi"]
        assert "mario@example.org" not in feats["sintesi"]
        assert "3331234567" not in feats["sintesi"]
        if targa_attesa:
            assert feats.get("targa_estratta") == targa_attesa

    # Regressione: segnalazione aperta da operatore su pneumatico/danno non deve
    # collassare su multa_ztl_pedaggio (mappata a tecnico/nota_tecnico del modello DAI).
    op_seg = client.post(
        "/veicoli/1/segnalazioni",
        headers=op_headers,
        json={
            "categoria": "danno",
            "testo": "Pneumatico anteriore destro forato al rientro su EB-TOR-001",
        },
    )
    assert op_seg.status_code == 201, op_seg.text
    op_cls = client.get(f"/analytics/classificazioni/{op_seg.json()['id']}", headers=op_headers)
    assert op_cls.status_code == 200
    assert op_cls.json()["categoria_prevista"] == "danno"
    assert op_cls.json()["features_estratte"].get("targa_estratta") == "EB-TOR-001"
