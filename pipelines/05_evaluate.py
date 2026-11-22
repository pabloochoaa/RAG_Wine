"""Fase 5 · Evaluación: línea base sin recuperación frente a RAG (léxico, semántico, híbrido).

    python pipelines/05_evaluate.py                          # todas las configuraciones
    python pipelines/05_evaluate.py --configs baseline hybrid
    python pipelines/05_evaluate.py --solo-recuperacion       # sin Gemini: solo métricas de recuperación
"""

import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation.run_eval import run  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="+", default=["baseline", "lexical", "semantic", "hybrid"])
    ap.add_argument("--solo-recuperacion", action="store_true")
    args = ap.parse_args()
    run(args.configs, retrieval_only=args.solo_recuperacion)
