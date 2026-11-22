"""Ajuste por vigencia y año: responder con la información actual, no con una instantánea.

- Si la pregunta menciona un año (p. ej. "en la campaña 2024"), se priorizan los
  fragmentos cuyo año de referencia coincide.
- Si no menciona ninguno y `prefer_current` está activo, se penaliza la normativa
  marcada como no vigente (vigente: false), para que gane la versión en vigor.
"""

from __future__ import annotations

import re

YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")


def years_in(query: str) -> set[int]:
    return {int(y) for y in YEAR.findall(query)}


def adjust_scores(results: list[tuple[int, float]], corpus: list[dict], query: str,
                  prefer_current: bool = True, outdated_penalty: float = 0.5,
                  year_boost: float = 1.5) -> list[tuple[int, float]]:
    # Por qué reordenar y no filtrar: un filtro duro dejaría fuera el contexto útil de otros
    # años (p. ej. "antes era 6.175 kg/ha"); multiplicar la puntuación prioriza sin descartar.
    years = years_in(query)
    out = []
    for i, s in results:
        c = corpus[i]
        if years:
            if c.get("anio_ref") in years:
                s *= year_boost
        elif prefer_current and c.get("capa") == "normativa" and c.get("vigente") is False:
            s *= outdated_penalty
        out.append((i, s))
    return sorted(out, key=lambda x: x[1], reverse=True)
