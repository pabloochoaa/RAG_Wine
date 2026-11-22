"""Consulta directa de las series anuales (data/processed/series_anuales.csv).

Por qué existe aparte del RAG: las preguntas de agregación ("¿cuánto creció la superficie
entre 2015 y 2025?") se responden mal recuperando fragmentos sueltos. Este módulo sirve
para verificar cifras, generar los gráficos de la memoria y, en una versión posterior,
como herramienta (function calling) que el LLM pueda invocar.

    python -m rag_rioja.tools.series                        # lista de indicadores
    python -m rag_rioja.tools.series "viñedo productivo"    # serie completa
    python -m rag_rioja.tools.series "viñedo productivo" 2024
"""

from __future__ import annotations

import sys

import pandas as pd

from ..config import get_path
from ..transform.clean import normalize_for_search


def load_series() -> pd.DataFrame:
    return pd.read_csv(get_path("processed") / "series_anuales.csv")


def find(indicador: str, anio: int | None = None) -> pd.DataFrame:
    df = load_series()
    mask = df["indicador"].map(normalize_for_search).str.contains(normalize_for_search(indicador), regex=False)
    if anio is not None:
        mask &= df["anio"] == anio
    return df.loc[mask, ["indicador", "anio", "valor", "doc_id", "pagina"]]


def variation(indicador: str, desde: int, hasta: int) -> dict:
    df = find(indicador)
    a = df.loc[df["anio"] == desde, "valor"]
    b = df.loc[df["anio"] == hasta, "valor"]
    if a.empty or b.empty:
        raise ValueError("No hay dato para alguno de los años")
    a, b = float(a.iloc[0]), float(b.iloc[0])
    return {"desde": a, "hasta": b, "diferencia": b - a, "variacion_pct": round(100 * (b - a) / a, 2)}


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print("\n".join(sorted(load_series()["indicador"].unique())))
    else:
        print(find(args[0], int(args[1]) if len(args) > 1 else None).to_string(index=False))
