"""Extracción de tablas de los PDF de estadísticas a CSV (data/interim/tables/<id>/).

Las tablas del Consejo cambian de formato entre años (cabeceras, decimales), así que
aquí solo se extraen "en bruto"; la limpieza y homogeneización se hace en
transform/tables_to_fichas.py.
"""

from __future__ import annotations

import csv

import pdfplumber

from ..config import get_path, load_sources, project_path

TABLE_TYPES = {"estadisticas"}


def extract_tables(src: dict) -> int:
    out_dir = get_path("interim") / "tables" / src["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    with pdfplumber.open(project_path(src["path"])) as pdf:
        for page in pdf.pages:
            for j, table in enumerate(page.extract_tables(), start=1):
                rows = [[(c or "").replace("\n", " ").strip() for c in row] for row in table]
                rows = [r for r in rows if any(r)]
                if len(rows) < 2:
                    continue
                with open(out_dir / f"p{page.page_number:03d}_t{j}.csv", "w", newline="",
                          encoding="utf-8") as f:
                    csv.writer(f).writerows(rows)
                n += 1
    return n


def extract_all() -> None:
    for src in load_sources():
        if src["tipo"] in TABLE_TYPES and project_path(src["path"]).exists():
            print(f"[OK] {src['id']}: {extract_tables(src)} tablas")
