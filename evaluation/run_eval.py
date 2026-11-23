"""Ejecuta el conjunto de preguntas sobre cada configuración y guarda resultados.

Salida: evaluation/results/<fecha>_<config>/ con respuestas.jsonl, resumen.json y la
configuración usada (settings.yaml), para que cada experimento sea reproducible.
"""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from rag_rioja.config import get_path, project_path

from .metrics import aggregate, score_answer, score_retrieval

QUESTIONS = Path(__file__).parent / "questions" / "preguntas.jsonl"


def load_questions() -> list[dict]:
    return [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]


def run(configs: list[str], retrieval_only: bool = False, pause_s: float = 1.0) -> dict:
    questions = load_questions()
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    summary = {}
    # Las configuraciones semántica e híbrida necesitan embeddings: si el índice se construyó
    # con --solo-bm25 se omiten con un aviso en lugar de abortar toda la evaluación
    manifest = json.loads((get_path("index") / "manifest.json").read_text(encoding="utf-8"))
    has_embeddings = bool(manifest.get("provider"))
    for cfg in configs:
        if retrieval_only and cfg == "baseline":
            continue
        if cfg in ("semantic", "hybrid") and not has_embeddings:
            print(f"[{cfg}] omitida: no hay embeddings en index/ "
                  f"(ejecuta pipelines/04_build_index.py sin --solo-bm25)")
            continue
        out_dir = get_path("results") / f"{stamp}_{cfg}{'_recuperacion' if retrieval_only else ''}"
        out_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(project_path("config/settings.yaml"), out_dir / "settings.yaml")

        if cfg == "baseline":
            from rag_rioja.generate.answer import BaselineLLM
            system, retriever = BaselineLLM(), None
        else:
            from rag_rioja.retrieve.retriever import Retriever
            retriever = Retriever(cfg)
            system = None
            if not retrieval_only:
                from rag_rioja.generate.answer import RAGPipeline
                system = RAGPipeline(retriever=retriever)

        rows = []
        with open(out_dir / "respuestas.jsonl", "w", encoding="utf-8") as f:
            for q in questions:
                row = {"id": q["id"], "tipo": q["tipo"], "perfil": q["perfil"]}
                if retriever is not None:
                    retrieved = retriever.search(q["pregunta"])
                    row.update(score_retrieval(q, retrieved))
                    row["recuperados"] = [c["doc_id"] for c in retrieved]
                if system is not None:
                    res = system.answer(q["pregunta"])
                    row.update(score_answer(q, res))
                    row["respuesta"] = res["respuesta"]
                    row["citadas"] = [s["doc_id"] for s in res["fuentes_citadas"]]
                    time.sleep(pause_s)
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

        agg = aggregate(rows)
        agg["por_tipo"] = {t: aggregate([r for r in rows if r["tipo"] == t]) for t in sorted({r["tipo"] for r in rows})}
        (out_dir / "resumen.json").write_text(json.dumps(agg, ensure_ascii=False, indent=1), encoding="utf-8")
        summary[cfg] = agg
        print(f"[{cfg}] {agg}")
    return summary
