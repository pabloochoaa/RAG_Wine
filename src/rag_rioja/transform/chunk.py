"""Fragmentación por párrafos con tamaño objetivo y solapamiento.

Cada fragmento conserva: página(s) de origen, la última cabecera detectada (sección)
y los metadatos del documento (capa, tipo, campaña, vigencia...), para poder citar
y filtrar por vigencia.

Por qué por párrafos y no por tamaño fijo: un corte a mitad de frase separa la cifra
de lo que significa ("5.850 kg" | "por hectárea para tintas"). Se agrupan párrafos
hasta ~1.200 caracteres (~300 tokens): bastante contexto para entender el dato y
lo bastante pequeño para que 8 fragmentos quepan holgados en el prompt. El
solapamiento de 200 caracteres evita perder la frase que queda en la frontera.
"""

from __future__ import annotations

import json
import re

from ..config import get_path, load_settings, load_sources
from .clean import clean_page, remove_repeated_lines
from .metadata import doc_metadata

# Cabeceras típicas: "5. RENDIMIENTO MÁXIMO.", "Artículo 12.", "b.4.2) Normas de Campaña.", "3. RENDIMIENTO DE CAMPAÑA 2026."
_HEADING = re.compile(
    r"^((\d+(\.\d+)*\.?|[a-z](\.\d+)*\))\s+[A-ZÁÉÍÓÚÑ][^\n]{2,90}|Art[íi]culo\s+\d+[^\n]{0,80}|[A-ZÁÉÍÓÚÑ0-9 ,.()\-]{6,80})$"
)


def _is_heading(line: str) -> bool:
    return bool(_HEADING.match(line.strip())) and not line.strip().endswith(",")


def split_paragraphs(pages: list[dict]) -> list[dict]:
    """Devuelve párrafos con su página y la sección vigente en ese punto."""
    texts = remove_repeated_lines([clean_page(p["texto"]) for p in pages])
    paras, section = [], ""
    for page, text in zip(pages, texts):
        buf: list[str] = []
        for line in text.splitlines():
            if _is_heading(line):
                if buf:
                    paras.append({"texto": " ".join(buf), "pagina": page["num"], "seccion": section})
                    buf = []
                section = line.strip()[:120]
                buf.append(line.strip())
            else:
                buf.append(line.strip())
                if line.rstrip().endswith((".", ":", ";")) and sum(len(b) for b in buf) > 300:
                    paras.append({"texto": " ".join(buf), "pagina": page["num"], "seccion": section})
                    buf = []
        if buf:
            paras.append({"texto": " ".join(buf), "pagina": page["num"], "seccion": section})
    return [p for p in paras if p["texto"].strip()]


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        cut = text.rfind(". ", start + max_chars // 2, end)
        end = cut + 1 if cut != -1 and end < len(text) else end
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return out


def chunk_paragraphs(paras: list[dict], max_chars: int, overlap: int, min_chars: int) -> list[dict]:
    chunks, cur, pages, section = [], "", [], ""

    def flush():
        nonlocal cur, pages
        if cur.strip():
            chunks.append({"texto": cur.strip(), "pagina_inicio": min(pages), "pagina_fin": max(pages),
                           "seccion": section})
            tail = cur[-overlap:] if overlap else ""
            cur = tail[tail.find(" ") + 1:] if " " in tail else tail
            pages = pages[-1:]

    for p in paras:
        for piece in _split_long(p["texto"], max_chars, overlap):
            if cur and len(cur) + len(piece) + 1 > max_chars and len(cur) >= min_chars:
                flush()
            if not cur.strip():
                section = p["seccion"]
            cur = f"{cur} {piece}".strip()
            pages.append(p["pagina"])
    if cur.strip() and (len(cur) >= min_chars or not chunks):
        flush()
    elif cur.strip() and chunks:
        chunks[-1]["texto"] += " " + cur.strip()
    return chunks


def chunk_document(doc: dict, src: dict, cfg: dict) -> list[dict]:
    paras = split_paragraphs(doc["paginas"])
    chunks = chunk_paragraphs(paras, cfg["max_chars"], cfg["overlap_chars"], cfg["min_chars"])
    meta = doc_metadata(src)
    return [{"chunk_id": f"{src['id']}#{i:04d}", **meta, **c} for i, c in enumerate(chunks)]


def chunk_all() -> int:
    cfg = load_settings()["chunking"]
    text_dir = get_path("interim") / "text"
    out = get_path("processed") / "chunks.jsonl"
    n = 0
    with open(out, "w", encoding="utf-8") as f:
        for src in load_sources():
            fp = text_dir / f"{src['id']}.json"
            if not fp.exists():
                continue
            doc = json.loads(fp.read_text(encoding="utf-8"))
            for c in chunk_document(doc, src, cfg):
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
                n += 1
    print(f"[OK] {n} fragmentos -> {out}")
    return n
