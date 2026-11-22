"""Scraping de la capa divulgativa: calificación de añadas en riojawine.com.

Por qué se recorre cosecha a cosecha: la página índice solo muestra 25 de las 101
añadas (el resto se carga con un botón "Cargar más" por JavaScript), pero cada año
tiene una URL estable /cosecha-<año>/ con la calificación oficial y, desde 1988,
el volumen calificado y una descripción de la campaña.

Salida (mismo formato que usa transform/tables_to_fichas.py):
  data/raw/divulgativa/anadas/<año>.json  {anio, calificacion, volumenes, url, fecha_captura, texto}
  data/raw/divulgativa/anadas/indice.json {url, fecha_captura, calificaciones: {año: calificación}}
"""

from __future__ import annotations

import json
import re
import time
from datetime import date

import requests
from bs4 import BeautifulSoup

from ..config import project_path

INDEX_URL = "https://riojawine.com/es/doca-rioja/anadas/"
YEAR_URL = "https://riojawine.com/es/la-denominacion/anadas/cosecha-{}/"
HEADERS = {"User-Agent": "Mozilla/5.0 (TFM UNIR - RAG DOCa Rioja; uso academico)"}
FIRST_YEAR = 1925  # primera añada calificada por el Consejo Regulador


def _page_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.find("main") or soup.body
    for tag in node.find_all(["script", "style", "nav", "footer", "form"]):
        tag.decompose()
    text = node.get_text("\n")
    text = re.split(r"\n\s*Otras añadas", text)[0]  # a partir de ahí es un listado repetido en todas las páginas
    return [l.strip() for l in text.splitlines() if l.strip()]


def parse_vintage(year: int, html: str, url: str) -> dict:
    lines = _page_lines(html)
    cal = lines[lines.index("Clasificación") + 1] if "Clasificación" in lines else None
    vol, body = {}, []
    for i, l in enumerate(lines):
        m = re.match(r"(Vino calificado|Tinto|Blanco|Rosado) / Millones de litros", l)
        if m and i + 1 < len(lines):
            vol[m.group(1).lower().replace(" ", "_") + "_mill_litros"] = float(
                lines[i + 1].replace(".", "").replace(",", "."))
    skip = {"Añadas", "Clasificación", cal}
    for l in lines:
        if l in skip or l.startswith("Cosecha ") or "/ Millones de litros" in l or re.fullmatch(r"[\d.,]+", l):
            continue
        body.append(l)
    return {"anio": year, "calificacion": cal, "volumenes": vol, "url": url,
            "fecha_captura": date.today().isoformat(), "texto": "\n".join(body)}


def scrape_anadas(pause_s: float = 2.0, last_year: int | None = None) -> list[dict]:
    out_dir = project_path("data/raw/divulgativa/anadas")
    out_dir.mkdir(parents=True, exist_ok=True)
    last_year = last_year or date.today().year
    fichas = []
    for year in range(last_year, FIRST_YEAR - 1, -1):
        url = YEAR_URL.format(year)
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            if r.status_code == 404:  # la añada del año en curso aún no está calificada
                continue
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR] {year}: {e}")
            continue
        ficha = parse_vintage(year, r.text, url)
        (out_dir / f"{year}.json").write_text(json.dumps(ficha, ensure_ascii=False, indent=1), encoding="utf-8")
        fichas.append(ficha)
        print(f"[OK] cosecha {year}: {ficha['calificacion']}")
        time.sleep(pause_s)  # pausa de cortesía: no saturar el servidor del Consejo

    indice = {"url": INDEX_URL, "fecha_captura": date.today().isoformat(),
              "calificaciones": {str(f["anio"]): f["calificacion"] for f in sorted(fichas, key=lambda x: x["anio"])}}
    (out_dir / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[OK] {len(fichas)} añadas")
    return fichas
