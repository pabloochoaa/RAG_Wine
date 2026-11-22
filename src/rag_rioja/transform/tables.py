"""Interpretación de las tablas extraídas de los PDF de estadísticas.

Las tablas del Consejo Regulador tienen cuatro particularidades que impiden usar
la primera fila como cabecera sin más:
  1. La primera fila es el título ("5-A. DISTRIBUCIÓN POR LOCALIDADES...").
  2. La cabecera ocupa 1-3 filas con celdas combinadas ("PRODUCCIÓN en kilogramos"
     sobre "TINTA | BLANCA | TOTAL"): se rellenan hacia la derecha y se concatenan.
  3. Hay bloques repetidos en paralelo para ahorrar espacio (3 columnas de municipios,
     años 1985-2004 junto a 2005-2025): se detectan y se separan.
  4. La etiqueta de fila se escribe solo una vez ("LA RIOJA" y debajo "AMPARABLE",
     "STOCK"...): se rellena hacia abajo y se combina con la subetiqueta.
"""

from __future__ import annotations

import re

_NUM = re.compile(r"^-?[\d.]+(,\d+)?%?$|^-+$")


def is_num(cell: str) -> bool:
    return bool(_NUM.match(cell.replace(" ", ""))) if cell else False


def to_float(cell: str) -> float | None:
    """'1.495,7969' -> 1495.7969 ; '59,09%' -> 59.09 ; '----' -> None (formato numérico español)."""
    c = cell.replace(" ", "").rstrip("%")
    if not c or set(c) <= {"-"}:
        return None
    try:
        return float(c.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _is_header_row(row: list[str]) -> bool:
    filled = [c for c in row if c]
    if not filled:
        return False
    # Fila de años (1985 | 1990 | ...) con la columna de etiquetas vacía: es cabecera aunque sea numérica
    if not row[0] and (len(row) < 2 or not row[1]):
        return True
    return sum(not is_num(c) for c in filled) / len(filled) > 0.5


def _fill_right(row: list[str]) -> list[str]:
    out, last = [], ""
    for i, c in enumerate(row):
        last = c or (last if i > 0 and out and out[-1] else "")
        out.append(c or last)
    return out


def parse_table(rows: list[list[str]]) -> tuple[str, list[tuple[str, list[tuple[str, str]]]]]:
    """Devuelve (título, [(etiqueta_fila, [(cabecera_columna, valor), ...]), ...])."""
    rows = [r for r in rows if any(r)]
    if not rows:
        return "", []
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]

    title = ""
    if sum(bool(c) for c in rows[0]) == 1 and not is_num(rows[0][0]):
        title, rows = rows[0][0], rows[1:]

    n_head = 0
    while n_head < min(3, len(rows) - 1) and _is_header_row(rows[n_head]):
        n_head += 1
    head, body = rows[:n_head], rows[n_head:]
    filled_head = [_fill_right(h) for h in head[:-1]] + head[-1:]  # solo las filas superiores son "combinadas"
    col_names = [" ".join(dict.fromkeys(h[j] for h in filled_head if h[j])) for j in range(width)]

    # Bloques paralelos: columnas cuya cabecera repite la de la columna 0 (LOCALIDAD, AÑOS...)
    starts = [0]
    key = next((h[0] for h in head if h[0]), None)
    if key:
        starts += [j for j in range(1, width) if any(h[j] == key for h in head)]
    bounds = list(zip(starts, starts[1:] + [width]))

    records = []
    for a, b in bounds:
        last_label = ""
        for r in body:
            cells = r[a:b]
            if not any(cells):
                continue
            main = cells[0] or last_label
            last_label = main
            sub = cells[1] if len(cells) > 1 and cells[1] and not is_num(cells[1]) else ""
            label = f"{main} - {sub}" if sub else main
            first_val = 2 if sub or (len(cells) > 1 and not cells[1] and not is_num(cells[1])) else 1
            pairs = [(col_names[a + j] or f"col{a + j}", v) for j, v in enumerate(cells) if j >= first_val and v]
            if label and pairs:
                records.append((label, pairs))
    return title, records
