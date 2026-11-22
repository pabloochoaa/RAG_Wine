"""Fase 2 · Extracción: texto por página (capa de texto u OCR en caché) y tablas a CSV.

    python pipelines/02_extract.py
"""

import _bootstrap  # noqa: F401
from rag_rioja.ingest import extract_pdf, extract_tables

if __name__ == "__main__":
    extract_pdf.extract_all()
    extract_tables.extract_all()
