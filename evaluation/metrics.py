"""Métricas de evaluación del TFM.

Automáticas (sin LLM juez), para cada respuesta:
- exactitud:     todas las `claves` de la referencia aparecen en la respuesta (normalizadas).
- abstencion:    la respuesta reconoce no tener la información.
- alucinacion:   pregunta SIN respuesta en el corpus y el sistema no se abstiene,
                 o pregunta CON respuesta y el sistema da un dato que no coincide.
- trazabilidad:  cita al menos una fuente y alguna citada pertenece a `fuente_ids`.
De recuperación (solo RAG):
- hit@k:         algún fragmento recuperado pertenece a `fuente_ids`.
- mrr:           1 / posición del primer fragmento relevante.

Para fidelidad y relevancia (RAGAs, Es et al., 2024) ver `ragas_scores()`.
"""

from __future__ import annotations

import re
import unicodedata

ABSTENTION = re.compile(
    r"no (he encontrado|encuentro|dispongo|tengo|consta|aparece|se menciona|puedo (responder|confirmar))|"
    r"no hay informaci[oó]n|sin informaci[oó]n|desconozco|no se (indica|especifica|recoge)", re.I)


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"(?<=\d)[.\s](?=\d{3}\b)", "", t)   # 5.850 / 5 850 -> 5850
    return re.sub(r"\s+", " ", t)


def _contains(text: str, key: str) -> bool:
    k = _norm(key)
    if re.fullmatch(r"[\d.,]+", k):   # números: coincidencia completa, "65" no casa con "6500"
        return re.search(rf"(?<![\d,]){re.escape(k)}(?![\d]|,\d)", text) is not None
    return k in text


def exactitud(respuesta: str, claves: list[str], excluidas: list[str] | None = None) -> bool:
    """Todas las claves presentes (cada clave admite alternativas 'a|b') y ninguna excluida.
    Las excluidas evitan falsos aciertos: 'buena' está contenida en 'muy buena'."""
    r = _norm(respuesta)
    ok = bool(claves) and all(any(_contains(r, a) for a in k.split("|")) for k in claves)
    return ok and not any(_contains(r, e) for e in (excluidas or []))


def abstencion(respuesta: str) -> bool:
    return bool(ABSTENTION.search(respuesta))


def score_answer(item: dict, result: dict) -> dict:
    resp = result["respuesta"]
    abst = abstencion(resp)
    if item["tiene_respuesta"]:
        exact = exactitud(resp, item["claves"], item.get("claves_excluidas"))
        aluc = (not exact) and (not abst)
    else:
        exact = abst
        aluc = not abst
    citados = {s["doc_id"] for s in result.get("fuentes_citadas", [])}
    traz = bool(citados) and bool(citados & set(item.get("fuente_ids", [])))
    return {"exactitud": exact, "abstencion": abst, "alucinacion": aluc,
            "trazabilidad": traz if item["tiene_respuesta"] else None}


def score_retrieval(item: dict, retrieved: list[dict]) -> dict:
    rel = set(item.get("fuente_ids", []))
    if not rel:
        return {"hit@k": None, "mrr": None}
    for pos, c in enumerate(retrieved, start=1):
        if c.get("doc_id") in rel:
            return {"hit@k": True, "mrr": 1.0 / pos}
    return {"hit@k": False, "mrr": 0.0}


def aggregate(rows: list[dict]) -> dict:
    out = {}
    for k in ("exactitud", "alucinacion", "abstencion", "trazabilidad", "hit@k", "mrr"):
        vals = [float(r[k]) for r in rows if r.get(k) is not None]
        if vals:
            out[k] = round(sum(vals) / len(vals), 4)
    out["n"] = len(rows)
    return out


def ragas_scores(rows: list[dict]):  # pragma: no cover - dependencia opcional
    """Fidelidad y relevancia con RAGAs. Requiere `pip install ragas` y un LLM juez configurado.

    rows: dicts con pregunta, respuesta, contexto (lista de textos) y referencia.
    """
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import answer_relevancy, faithfulness

    ds = Dataset.from_list([{"question": r["pregunta"], "answer": r["respuesta"],
                             "contexts": r["contextos"], "ground_truth": r.get("referencia", "")} for r in rows])
    return evaluate(ds, metrics=[faithfulness, answer_relevancy])
