"""Extracción de texto página a página.

Estrategia por página:
1. Capa de texto del PDF (pypdf).
2. Si la página tiene menos de `min_chars_per_page` caracteres, se considera escaneada
   y se usa el OCR precalculado de data/interim/ocr/<id>.json.
3. Si no hay OCR en caché y `run_ocr_if_missing` es true, se ejecuta Tesseract.

Salida: data/interim/text/<id>.json con {id, path, paginas: [{num, texto, origen}]}.
"""

from __future__ import annotations

import json
import logging
import warnings

import pypdf

from ..config import get_path, load_settings, load_sources, project_path

logging.getLogger("pypdf").setLevel(logging.ERROR)


def _load_ocr_cache(doc_id: str) -> dict[str, str]:
    f = get_path("ocr_cache") / f"{doc_id}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["paginas"]
    return {}


def _run_ocr(pdf_path, page_numbers: list[int], lang: str, dpi: int) -> dict[str, str]:
    import pypdfium2 as pdfium
    import pytesseract

    doc = pdfium.PdfDocument(str(pdf_path))
    out = {}
    for n in page_numbers:
        img = doc[n - 1].render(scale=dpi / 72).to_pil()
        out[str(n)] = pytesseract.image_to_string(img, lang=lang)
    return out


def extract_document(src: dict) -> dict:
    cfg = load_settings()["extraction"]
    pdf_path = project_path(src["path"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # pypdf avisa de PDF mal formados que aun así se leen bien
        # pypdf para el texto corrido: es puro Python (sin dependencias del sistema) y rápido;
        # pdfplumber se reserva para las tablas, donde sí aporta la posición de las celdas
        reader = pypdf.PdfReader(str(pdf_path))
        layer = [(p.extract_text() or "").strip() for p in reader.pages]

    # Una página con texto real tiene ~2.000 caracteres; con <200 es un escaneo o una página de imagen
    low = [i + 1 for i, t in enumerate(layer) if len(t) < cfg["min_chars_per_page"]]
    ocr = _load_ocr_cache(src["id"]) if low else {}
    missing = [n for n in low if str(n) not in ocr]
    if missing and cfg.get("run_ocr_if_missing"):
        ocr.update(_run_ocr(pdf_path, missing, cfg["ocr_lang"], cfg["ocr_dpi"]))
        missing = []

    pages = []
    for i, text in enumerate(layer, start=1):
        if i in low and str(i) in ocr and len(ocr[str(i)].strip()) > len(text):
            pages.append({"num": i, "texto": ocr[str(i)], "origen": "ocr"})
        else:
            pages.append({"num": i, "texto": text, "origen": "texto"})

    if missing:
        print(f"[AVISO] {src['id']}: {len(missing)} páginas sin texto ni OCR ({missing[:5]}...)")
    return {"id": src["id"], "path": src["path"], "paginas": pages}


def extract_all() -> list[str]:
    out_dir = get_path("interim") / "text"
    out_dir.mkdir(parents=True, exist_ok=True)
    done = []
    for src in load_sources():
        if not project_path(src["path"]).exists():
            print(f"[FALTA] {src['path']} (ejecuta pipelines/01_download.py)")
            continue
        doc = extract_document(src)
        (out_dir / f"{src['id']}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        n_ocr = sum(p["origen"] == "ocr" for p in doc["paginas"])
        print(f"[OK] {src['id']}: {len(doc['paginas'])} págs ({n_ocr} con OCR)")
        done.append(src["id"])
    return done
