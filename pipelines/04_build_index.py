"""Fase 4 · Indexación: BM25 + embeddings.

    python pipelines/04_build_index.py                     # proveedor de settings.yaml
    python pipelines/04_build_index.py --provider gemini   # embeddings vía API
    python pipelines/04_build_index.py --solo-bm25         # sin embeddings (pruebas rápidas)
"""

import argparse

import _bootstrap  # noqa: F401
from rag_rioja.index.vector_store import build_index

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["bge-m3", "gemini"])
    ap.add_argument("--solo-bm25", action="store_true")
    args = ap.parse_args()
    print(build_index(with_embeddings=not args.solo_bm25, provider=args.provider))
