"""Limpieza de texto extraído de PDF (cabeceras repetidas, guiones de corte, espacios)."""

from __future__ import annotations

import re
from collections import Counter

_BOE_NOISE = re.compile(r"^(cve: BOE-[A-Z]-\d{4}-\d+|Verificable en https?://www\.boe\.es|BOLETÍN OFICIAL DEL ESTADO.*|D\. L\.: M-1/1958.*)$", re.I)


def clean_page(text: str) -> str:
    text = text.replace("­", "").replace("\xa0", " ")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # palabra cortada a final de línea
    text = re.sub(r"[ \t]+", " ", text)
    lines = [l.strip() for l in text.splitlines()]
    lines = [l for l in lines if l and not _BOE_NOISE.match(l)]
    return "\n".join(lines)


def remove_repeated_lines(pages: list[str], min_ratio: float = 0.5) -> list[str]:
    """Quita líneas que se repiten en más de la mitad de las páginas (cabeceras/pies).

    Por qué: "MEMORIA ANUAL | CONSEJO REGULADOR..." aparece en todas las páginas; si se
    queda, BM25 lo puntúa en cada fragmento y los embeddings se parecen artificialmente.
    """
    if len(pages) < 4:
        return pages
    counts = Counter(l for p in pages for l in set(p.splitlines()) if len(l) < 120)
    limit = max(3, int(len(pages) * min_ratio))
    repeated = {l for l, c in counts.items() if c >= limit}
    return ["\n".join(l for l in p.splitlines() if l not in repeated) for p in pages]


def normalize_for_search(text: str) -> str:
    """Minúsculas sin tildes, para búsqueda léxica."""
    import unicodedata

    t = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in t if not unicodedata.combining(c))
