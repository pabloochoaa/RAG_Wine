"""Fase 3 · Transformación: limpieza, fragmentación con metadatos y fichas de tablas/añadas.

    python pipelines/03_transform.py
"""

import _bootstrap  # noqa: F401
from rag_rioja.transform.chunk import chunk_all
from rag_rioja.transform.tables_to_fichas import build_fichas

if __name__ == "__main__":
    chunk_all()
    build_fichas()
