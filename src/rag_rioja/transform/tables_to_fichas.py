"""Convierte datos estructurados en "fichas" de texto que se indexan como un fragmento más.

Por qué fichas y no tablas: el recuperador y el LLM trabajan con texto. Una fila de tabla
convertida en frase autocontenida ("Estadísticas 2025 · 5-A. Distribución por localidades ·
HARO: hectáreas tintas = 1.030,19; ...") se recupera por BM25 y por embeddings igual que
un párrafo, y se puede citar con su página.

Tres tipos de ficha:
  - Añadas (capa divulgativa): una por año con calificación, volúmenes y descripción.
  - Filas de tablas de estadísticas: una por fila, con título de tabla y cabeceras reales.
  - Series anuales (tablas 1-A/1-B y 18): una ficha por indicador y año, más una con la
    serie completa. Si dos publicaciones dan el mismo dato, gana la más reciente
    (las cifras se revisan de un año a otro).
"""

from __future__ import annotations

import csv
import json
import re

from ..config import get_path, load_sources, project_path
from .metadata import doc_metadata
from .tables import parse_table, to_float

MAX_FICHA_CHARS = 1200
SERIES_TABLES = re.compile(r"(1-A|1-B)\b.*EVOLUCI[OÓ]N|EVOLUCI[OÓ]N DE LA COMERCIALIZACI[OÓ]N", re.I)
YEAR = re.compile(r"^(19|20)\d{2}$")


def _divulgativa_meta(anio: int, url: str) -> dict:
    return {"doc_id": f"anada_{anio}", "capa": "divulgativa", "tipo": "calificacion_anadas",
            "fuente": "Consejo Regulador DOCa Rioja (riojawine.com)", "url": url, "anio_ref": anio,
            "titulo": f"Calificación de la añada {anio}", "vigente": None,
            "pagina_inicio": None, "pagina_fin": None, "seccion": "Añadas"}


def fichas_anadas() -> list[dict]:
    d = project_path("data/raw/divulgativa/anadas")
    out = []
    for f in sorted(d.glob("[12][0-9][0-9][0-9].json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        vol = a.get("volumenes", {})
        vol_txt = ""
        if vol.get("vino_calificado_mill_litros"):
            vol_txt = f" Se calificaron {vol['vino_calificado_mill_litros']:.2f} millones de litros de vino".replace(".", ",")
            partes = [f"{k.split('_')[0]} {v:.2f}".replace(".", ",") for k, v in vol.items() if k != "vino_calificado_mill_litros"]
            vol_txt += (f" ({', '.join(partes)} millones de litros)." if partes else ".")
        head = f"La cosecha (añada) {a['anio']} de la DOCa Rioja recibió del Consejo Regulador la calificación oficial '{a['calificacion']}'.{vol_txt}"
        # Ficha corta con el dato clave + fragmentos con la descripción (si la hay), para que la
        # calificación no quede diluida en un texto largo
        out.append({"chunk_id": f"anada_{a['anio']}#0000", **_divulgativa_meta(a["anio"], a["url"]), "texto": head})
        body = a.get("texto", "")
        for i in range(0, len(body), 1000):
            out.append({"chunk_id": f"anada_{a['anio']}#{i // 1000 + 1:04d}", **_divulgativa_meta(a["anio"], a["url"]),
                        "texto": f"Añada {a['anio']} ({a['calificacion']}): {body[i:i + 1000]}"})
    return out


def _iter_tables():
    base = get_path("interim") / "tables"
    for src in load_sources():
        tdir = base / src["id"]
        if tdir.exists():
            for csv_path in sorted(tdir.glob("*.csv")):
                rows = list(csv.reader(open(csv_path, encoding="utf-8")))
                yield src, csv_path, int(csv_path.stem[1:4]), *parse_table(rows)


def fichas_tablas() -> list[dict]:
    out = []
    for src, csv_path, page, title, records in _iter_tables():
        meta = doc_metadata(src)
        for k, (label, pairs) in enumerate(records, start=1):
            vals = "; ".join(f"{h}: {v}" for h, v in pairs)
            texto = f"{meta['titulo']} · {title or 'tabla'} (pág. {page}) · {label}: {vals}"
            out.append({"chunk_id": f"{src['id']}#{csv_path.stem}_r{k:03d}", **meta,
                        "pagina_inicio": page, "pagina_fin": page, "seccion": title[:120],
                        "texto": texto[:MAX_FICHA_CHARS]})
    return out


def build_series() -> list[dict]:
    """Series anuales limpias -> data/processed/series_anuales.csv (también útil para gráficos de la memoria)."""
    best: dict[tuple[str, int], dict] = {}
    for src, _csv, page, title, records in _iter_tables():
        if not SERIES_TABLES.search(title or ""):
            continue
        pub = int(src.get("anio_datos") or 0)
        for label, pairs in records:
            if YEAR.match(label):  # tabla 18: la fila es el año y las columnas los indicadores
                rows = [(f"Comercialización {h.lower()}", int(label), v) for h, v in pairs if "%" not in h]
            else:                  # tablas 1-A/1-B: la fila es el indicador y las columnas los años
                rows = [(label, int(h), v) for h, v in pairs if YEAR.match(h)]
            for ind, year, v in rows:
                val = to_float(v)
                if val is None:
                    continue
                ind = re.sub(r"\s+", " ", ind.replace("*", "")).strip()
                k = (ind, year)
                if k not in best or pub > best[k]["anio_publicacion"]:
                    best[k] = {"indicador": ind, "anio": year, "valor": val, "valor_texto": v,
                               "doc_id": src["id"], "anio_publicacion": pub, "pagina": page, "tabla": title[:80]}
    series = sorted(best.values(), key=lambda r: (r["indicador"], r["anio"]))
    out = get_path("processed") / "series_anuales.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(series[0].keys()) if series else ["indicador"])
        w.writeheader()
        w.writerows(series)
    return series


def fichas_series(series: list[dict]) -> list[dict]:
    srcs = {s["id"]: s for s in load_sources()}
    out, by_ind = [], {}
    for r in series:
        by_ind.setdefault(r["indicador"], []).append(r)
        meta = doc_metadata(srcs[r["doc_id"]]) | {"anio_ref": r["anio"]}
        out.append({"chunk_id": f"serie::{r['indicador'][:40]}::{r['anio']}", **meta,
                    "pagina_inicio": r["pagina"], "pagina_fin": r["pagina"], "seccion": "Serie anual",
                    "texto": f"DOCa Rioja, año {r['anio']}: {r['indicador']} = {r['valor_texto']} "
                             f"(fuente: {meta['titulo']}, tabla «{r['tabla']}»)."})
    for ind, rows in by_ind.items():
        last = rows[-1]
        meta = doc_metadata(srcs[last["doc_id"]]) | {"anio_ref": None}
        serie = "; ".join(f"{r['anio']}: {r['valor_texto']}" for r in rows)
        out.append({"chunk_id": f"serie::{ind[:40]}::todas", **meta, "pagina_inicio": last["pagina"],
                    "pagina_fin": last["pagina"], "seccion": "Serie anual",
                    "texto": f"Evolución anual en la DOCa Rioja de {ind}: {serie}."[:MAX_FICHA_CHARS * 2]})
    return out


def build_fichas() -> int:
    series = build_series()
    fichas = fichas_anadas() + fichas_tablas() + fichas_series(series)
    out = get_path("processed") / "fichas.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for x in fichas:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"[OK] {len(fichas)} fichas ({len(series)} datos de series anuales) -> {out}")
    return len(fichas)
