"""Fase 1 · Descarga: PDF de config/sources.yaml que falten + scraping de añadas.

    python pipelines/01_download.py            # PDF que falten y añadas
    python pipelines/01_download.py --sin-web  # solo PDF
"""

import argparse

import _bootstrap  # noqa: F401
from rag_rioja.ingest.download import download_all
from rag_rioja.ingest.scrape_web import scrape_anadas

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-web", action="store_true", help="no hace scraping de las páginas de añadas")
    args = ap.parse_args()
    res = download_all()
    print(f"\nDescargados: {len(res['descargados'])} · ya existían: {len(res['ya_existian'])} · fallidos: {len(res['fallidos'])}")
    if not args.sin_web:
        scrape_anadas()
