"""Inferenza live per la classificazione automatica delle segnalazioni (modello DAI).

Carica l'artefatto portabile ``dai/modelli/classificatore_v1.json.gz`` esportato
dal notebook ``05_classificatore_comunicazioni.ipynb`` ed esegue inferenza in
Python puro (zero pickle, zero dipendenze ML nell'immagine API, ~25 ms su CPU):

- **Categoria (16 classi → 3 app):** ``TF-IDF (1–2 gram, sublinear_tf) + LogisticRegression``.
- **Urgenza (bassa/media/alta):** **RAG k-NN ``char_wb`` (3–5, k=5)** su matrice CSC.
- **Pre-processing PII-free:** depura email, telefoni, P.IVA, CF, IBAN, firme e
  intestazioni prima di vettorizzazione e sintesi estrattiva.

Regola non negoziabile (AGENTS.md §5.7): il testo libero è input non fidato.
Questo modulo produce solo una ``ClassificazioneSegnalazione`` in attesa di
validazione umana (``validato_da=None``) e non altera mai lo stato di veicoli,
prenotazioni o la categoria inserita dall'utente.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import gzip
import heapq
import json
import logging
import math
import os
from pathlib import Path
import re
import threading
from typing import Any

from sqlalchemy.orm import Session

from ..config import settings
from ..models import ClassificazioneSegnalazione, Segnalazione

log = logging.getLogger("buby.classificatore")

# Pattern depurazione PII (allineati a notebook 05 + export_dai.py)
_RE_EMAIL = re.compile(r"\b[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_RE_IBAN = re.compile(r"\bIT\d{2}[A-Z0-9]{10,27}\b", re.I)
_RE_CF = re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", re.I)
_RE_TEL = re.compile(r"(?<!\d)(?:\+39\s*)?(?:3\d{2}|0\d{1,3})[\s.-]?\d{3}[\s.-]?\d{3,4}(?!\d)")
_RE_PIVA = re.compile(r"\b(?:IT)?\d{11}\b")
_RE_CALL = re.compile(r"^.*?\([^)]{2,35}\)\s*-\s*[^:]+:\s*", re.I)
_RE_CORP = re.compile(
    r"\b(?:s\.?r\.?l\.?|s\.?p\.?a\.?|s\.?n\.?c\.?|s\.?a\.?s\.?|consulting|edilizia|trasporti|logistica)\b",
    re.I,
)
_RE_FOOTER = re.compile(
    r"(?:get\s+\w*ou\w*l\w*k|inviat\w*\s+da|s?ent\s+fr?om\s+my|iphone|android)",
    re.I,
)
_RE_SIGNOFF = re.compile(
    r"^(?:distint\w*\s+salut|cordial|in\s+attes\w*\s+di\b|grazie\s+mill|"
    r"grazie\s+e\s+salut|grazie\.?$|salut\w*\.?$|un\s+salut|a\s+prest|"
    r"best\s+regard|kind\s+regard|regard|merci|mit\s+freundlich)",
    re.I,
)

# Pattern estrazione targa / codice asset e-bike / codice veicolo DAI
_RE_TARGA = re.compile(r"\b([A-Z]{2})[\s-]?(\d{3})[\s-]?([A-Z]{2})\b", re.I)
_RE_EB = re.compile(r"\b(EB)[\s-]?(TOR|ALB|BAR|STR|CAS)[\s-]?(\d{3})\b", re.I)
_RE_IDV = re.compile(r"(?<!EB-)(?<!EB\s)\b(TOR|ALB|BAR|STR|CAS)[\s-]?(\d{2})\b", re.I)

# Tokenizzatori equivalenti a scikit-learn TfidfVectorizer (word 1-2 e char_wb 3-5)
_RE_TOKEN_WORD = re.compile(r"(?u)\b\w\w+\b")
_RE_WHITESPACE = re.compile(r"\s+")
_RE_SALUTO = re.compile(
    r"^(?:spett\.?le\s+buby\s+rent|gentil\w*\s+(?:buby\s+rent|staff|team|servizio\s+clienti|ufficio|\w+)|"
    r"egregi\s+signori|buongiorno|buonasera|salve|ciao|hello|hi|bonjour|dear\s+[\w\s]{1,25})[,!.:\s-]+",
    re.I,
)
_RE_ALLEGATO = re.compile(r"(?:v\.?\s*foto|vedi\s+allegat\w*)\.?", re.I)

_VALORI_DISABILITATI = {"disabled", "off", "none", "false", "0"}
_DEFAULT_FILENAME = "classificatore_v1.json.gz"


def rimuovi_pii(testo: str | None, canale: str = "") -> str:
    """Rimuove intestazioni, firme e identificatori personali dal testo libero."""
    if not testo:
        return ""
    s = str(testo).strip()
    if canale == "modulo_web" and s.count("|") >= 3:
        ultima_parte = s.split("|", 3)[3]
        s = ultima_parte.split(":", 1)[1] if ":" in ultima_parte else ultima_parte
    elif canale == "telefonata_trascritta":
        s = _RE_CALL.sub("", s)
    elif canale == "email":
        righe = [r.strip() for r in re.split(r"\r?\n", s) if r.strip()]
        tenute: list[str] = []
        for i, riga in enumerate(righe):
            if _RE_FOOTER.search(riga):
                break
            if i > 0 and len(riga) <= 45 and _RE_SIGNOFF.match(riga):
                break
            tenute.append(riga)
        while (
            len(tenute) >= 2
            and len(tenute[-1]) <= 50
            and len(tenute[-1].split()) <= 5
            and (not re.search(r"[.?!€\d]", tenute[-1]) or _RE_CORP.search(tenute[-1]))
        ):
            tenute = tenute[:-1]
        s = " ".join(tenute)
    s = _RE_EMAIL.sub("[EMAIL]", s)
    s = _RE_IBAN.sub("[IBAN]", s)
    s = _RE_CF.sub("[CF]", s)
    s = _RE_TEL.sub("[TELEFONO]", s)
    s = _RE_PIVA.sub("[PIVA]", s)
    return _RE_WHITESPACE.sub(" ", s).strip()


def estrai_targa(
    oggetto: str | None,
    testo: str | None,
    idv_to_targa: dict[str, str] | None = None,
) -> str | None:
    """Estrae una targa auto/furgone, codice asset e-bike o codice veicolo DAI."""
    s = f"{oggetto or ''} {testo or ''}"
    if m := _RE_TARGA.search(s):
        return f"{m.group(1)}{m.group(2)}{m.group(3)}".upper()
    if m := _RE_EB.search(s):
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}".upper()
    if m := _RE_IDV.search(s):
        idv = f"{m.group(1)}-{m.group(2)}".upper()
        return (idv_to_targa or {}).get(idv, idv)
    return None


def sintesi_estrattiva(
    testo_no_pii: str,
    oggetto_no_pii: str = "",
    max_len: int = 140,
) -> str:
    """Estrae una breve sintesi in italiano priva di PII (max ``max_len`` caratteri)."""
    t = _RE_WHITESPACE.sub(" ", (testo_no_pii or "").strip())
    o = _RE_WHITESPACE.sub(" ", (oggetto_no_pii or "").strip())
    base = t if len(re.sub(r"[^A-Za-z0-9À-ÿ]", "", t)) >= 3 else o
    if not base:
        return "Segnalazione cliente senza testo."
    base = _RE_SALUTO.sub("", base).strip() or base
    if _RE_ALLEGATO.fullmatch(base) and o and o.lower() not in ("contatti", "info", "segnalazione"):
        base = f"{o} ({base})"
    parti = re.split(r"(?<=[.!?])\s+", base)
    frase = parti[0].strip() if parti else base
    if len(frase) < 25 and len(parti) > 1:
        frase = f"{frase} {parti[1].strip()}"
    if len(frase) > max_len:
        taglio = frase[: max_len - 1]
        frase = (taglio.rsplit(" ", 1)[0] if " " in taglio else taglio).rstrip(" ,;:") + "…"
    return frase[0].upper() + frase[1:] if frase else base


def _tfidf_word_12(text: str, vocab: dict[str, int], idf: list[float]) -> dict[int, float]:
    toks = _RE_TOKEN_WORD.findall(text.lower())
    counts = Counter(toks)
    for i in range(len(toks) - 1):
        counts[f"{toks[i]} {toks[i + 1]}"] += 1
    vec: dict[int, float] = {}
    norm2 = 0.0
    for term, cnt in counts.items():
        idx = vocab.get(term)
        if idx is not None:
            w = (1.0 + math.log(cnt)) * idf[idx]
            vec[idx] = w
            norm2 += w * w
    if norm2 > 0.0:
        inv = 1.0 / math.sqrt(norm2)
        for idx in vec:
            vec[idx] *= inv
    return vec


def _tfidf_char_wb_35(text: str, vocab: dict[str, int], idf: list[float]) -> dict[int, float]:
    counts: Counter[str] = Counter()
    for word in _RE_WHITESPACE.sub(" ", text.lower()).split():
        padded = f" {word} "
        lw = len(padded)
        for n in (3, 4, 5):
            for i in range(lw - n + 1):
                counts[padded[i : i + n]] += 1
    vec: dict[int, float] = {}
    norm2 = 0.0
    for term, cnt in counts.items():
        idx = vocab.get(term)
        if idx is not None:
            w = (1.0 + math.log(cnt)) * idf[idx]
            vec[idx] = w
            norm2 += w * w
    if norm2 > 0.0:
        inv = 1.0 / math.sqrt(norm2)
        for idx in vec:
            vec[idx] *= inv
    return vec


@dataclass(frozen=True)
class RisultatoClassificazione:
    categoria_prevista: str
    categoria_dettagliata: str
    urgenza_prevista: str
    confidence_score: float
    modello_utilizzato: str
    sintesi: str
    targa_estratta: str | None

    def features_estratte(self) -> dict[str, str]:
        features: dict[str, str] = {
            "categoria_dettagliata": self.categoria_dettagliata,
            "sintesi": self.sintesi,
        }
        if self.targa_estratta:
            features["targa_estratta"] = self.targa_estratta
        return features


class ClassificatoreSegnalazioni:
    """Motore di inferenza in memoria caricato da ``classificatore_v1.json.gz``."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.modello_versione: str = str(payload.get("modello_versione") or "tfidf_logreg_rag_knn_v1")
        self.mappa_categoria_app: dict[str, str] = dict(payload["mappa_categoria_app"])
        self.idv_to_targa: dict[str, str] = dict(payload.get("idv_to_targa") or {})

        cat = payload["cat"]
        self._cat_classes: list[str] = list(cat["classes"])
        self._cat_intercept: list[float] = [float(x) for x in cat["intercept"]]
        self._cat_vocab: dict[str, int] = dict(cat["vocab"])
        self._cat_idf: list[float] = [float(x) for x in cat["idf"]]
        self._cat_coef: list[list[float]] = cat["coef"]

        rag = payload["rag"]
        self._rag_k: int = int(rag["k"])
        self._urg_classes: list[str] = list(rag["urg_classes"])
        self._urg_labels: list[int] = list(rag["urg_labels"])
        self._rag_vocab: dict[str, int] = dict(rag["vocab"])
        self._rag_idf: list[float] = [float(x) for x in rag["idf"]]
        self._csc_indptr: list[int] = list(rag["csc_indptr"])
        self._csc_indices: list[int] = list(rag["csc_indices"])
        self._csc_data: list[float] = list(rag["csc_data"])

    @classmethod
    def da_file(cls, percorso: Path) -> ClassificatoreSegnalazioni:
        opener = gzip.open if percorso.suffix == ".gz" else open
        with opener(percorso, "rt", encoding="utf-8") as fh:
            return cls(json.load(fh))

    def classifica(
        self,
        testo: str,
        *,
        oggetto: str = "",
        mittente_tipo: str = "cliente",
        canale: str = "modulo_web",
    ) -> RisultatoClassificazione:
        oggetto_no_pii = rimuovi_pii(oggetto, "")
        testo_no_pii = rimuovi_pii(testo, canale)
        targa = estrai_targa(oggetto, testo, self.idv_to_targa)
        sintesi = sintesi_estrattiva(testo_no_pii, oggetto_no_pii)

        feature_text = f"[{mittente_tipo}] [{canale}] {oggetto_no_pii} {testo_no_pii}".strip()

        # 1) Categoria (TF-IDF 1-2 gram + LogisticRegression multinomiale)
        x = _tfidf_word_12(feature_text, self._cat_vocab, self._cat_idf)
        n_cls = len(self._cat_classes)
        logits = [
            self._cat_intercept[c] + sum(val * self._cat_coef[c][j] for j, val in x.items())
            for c in range(n_cls)
        ]
        max_z = max(logits)
        exps = [math.exp(z - max_z) for z in logits]
        somma_exp = sum(exps)
        best_c = max(range(n_cls), key=lambda c: exps[c])
        cat_dettagliata = self._cat_classes[best_c]
        cat_app = self.mappa_categoria_app.get(cat_dettagliata, "altro")
        confidence = round(exps[best_c] / somma_exp, 4)

        # 2) Urgenza (RAG k-NN char_wb 3-5 pesato per similarità coseno)
        q = _tfidf_char_wb_35(feature_text, self._rag_vocab, self._rag_idf)
        scores: dict[int, float] = {}
        indptr = self._csc_indptr
        indices = self._csc_indices
        cdata = self._csc_data
        for tid, qv in q.items():
            for pos in range(indptr[tid], indptr[tid + 1]):
                doc_id = indices[pos]
                scores[doc_id] = scores.get(doc_id, 0.0) + qv * cdata[pos]

        if scores:
            top_k = heapq.nlargest(self._rag_k, scores.items(), key=lambda kv: kv[1])
            voti: dict[str, float] = {}
            for doc_id, sim in top_k:
                urg = self._urg_classes[self._urg_labels[doc_id]]
                voti[urg] = voti.get(urg, 0.0) + sim + 1e-6
            urgenza = max(voti.items(), key=lambda kv: kv[1])[0]
        else:
            urgenza = "media"

        return RisultatoClassificazione(
            categoria_prevista=cat_app,
            categoria_dettagliata=cat_dettagliata,
            urgenza_prevista=urgenza,
            confidence_score=confidence,
            modello_utilizzato=self.modello_versione,
            sintesi=sintesi,
            targa_estratta=targa,
        )


_lock = threading.Lock()
_cache_percorso: str | None = None
_cache_modello: ClassificatoreSegnalazioni | None = None


def reset_cache() -> None:
    """Svuota il modello in memoria (utile nei test)."""
    global _cache_percorso, _cache_modello
    with _lock:
        _cache_percorso = None
        _cache_modello = None


def _risolvi_percorso_modello() -> Path | None:
    env_val = (os.getenv("CLASSIFICATORE_MODEL_PATH") or settings.classificatore_model_path).strip()
    if env_val.lower() in _VALORI_DISABILITATI:
        return None
    if env_val:
        return Path(env_val)

    candidati = [Path("/dai/modelli") / _DEFAULT_FILENAME]
    parents = Path(__file__).resolve().parents
    if len(parents) > 4:
        candidati.append(parents[4] / "dai" / "modelli" / _DEFAULT_FILENAME)
    for candidato in candidati:
        if candidato.is_file():
            return candidato
    return None


def carica_classificatore() -> ClassificatoreSegnalazioni | None:
    """Carica (con cache thread-safe) il classificatore DAI; ``None`` se non disponibile."""
    global _cache_percorso, _cache_modello
    percorso = _risolvi_percorso_modello()
    chiave = str(percorso) if percorso is not None else ""
    if _cache_percorso == chiave:
        return _cache_modello

    with _lock:
        if _cache_percorso == chiave:
            return _cache_modello
        if percorso is None or not percorso.is_file():
            _cache_percorso = chiave
            _cache_modello = None
            return None
        try:
            modello = ClassificatoreSegnalazioni.da_file(percorso)
        except Exception as exc:  # noqa: BLE001
            log.warning(
                "classificatore_non_caricato path=%s error_type=%s",
                percorso.name,
                type(exc).__name__,
            )
            _cache_percorso = chiave
            _cache_modello = None
            return None
        _cache_percorso = chiave
        _cache_modello = modello
        log.info(
            "classificatore_caricato modello=%s path=%s",
            modello.modello_versione,
            percorso.name,
        )
        return modello


def classifica_segnalazione_in_sessione(
    db: Session,
    segnalazione: Segnalazione,
    *,
    mittente_tipo: str = "cliente",
    canale: str = "modulo_web",
) -> ClassificazioneSegnalazione | None:
    """Classifica una segnalazione appena inserita (dopo ``db.flush()``, prima del commit).

    In caso di modello assente o errore non blocca mai la creazione della segnalazione
    e non registra mai dati personali nei log.
    """
    modello = carica_classificatore()
    if modello is None or segnalazione.id is None:
        return None
    try:
        esito = modello.classifica(
            segnalazione.testo,
            oggetto=segnalazione.oggetto or "",
            mittente_tipo=mittente_tipo,
            canale=canale,
        )
        classif = ClassificazioneSegnalazione(
            segnalazione_id=segnalazione.id,
            categoria_prevista=esito.categoria_prevista,
            urgenza_prevista=esito.urgenza_prevista,
            confidence_score=esito.confidence_score,
            modello_utilizzato=esito.modello_utilizzato,
            features_estratte=json.dumps(esito.features_estratte(), ensure_ascii=False)[:2000],
        )
        db.add(classif)
        return classif
    except Exception as exc:  # noqa: BLE001
        log.warning(
            "classificazione_live_fallita segnalazione_id=%s error_type=%s",
            segnalazione.id,
            type(exc).__name__,
        )
        return None
