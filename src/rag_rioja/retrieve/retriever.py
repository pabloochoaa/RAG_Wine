"""Recuperación léxica (BM25), semántica (embeddings) e híbrida (Reciprocal Rank Fusion).

Las tres estrategias comparten interfaz para poder compararlas en la evaluación:
    Retriever(strategy="hybrid").search("¿rendimiento máximo de uva tinta en 2026?")
"""

from __future__ import annotations

import numpy as np

from ..config import load_settings
from ..index.vector_store import VectorStore
from .filters import adjust_scores


def rrf(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: suma 1/(k + posición) de cada ranking.

    Por qué RRF y no sumar puntuaciones: BM25 da valores de 0 a ~30 y el coseno de -1 a 1,
    así que no son comparables; RRF solo usa posiciones y no necesita calibrar pesos.
    k=60 es el valor del artículo original (Cormack et al., 2009) y suaviza el peso del primer puesto.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for pos, idx in enumerate(ranking, start=1):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + pos)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


class Retriever:
    def __init__(self, strategy: str | None = None, store: VectorStore | None = None):
        self.cfg = load_settings()["retrieval"]
        self.strategy = strategy or self.cfg["strategy"]
        self.store = store or VectorStore()
        self.embedder = None
        if self.strategy in ("semantic", "hybrid"):
            if self.store.embeddings is None:
                raise RuntimeError("No hay embeddings en index/. Ejecuta pipelines/04_build_index.py "
                                   "o usa strategy='lexical'.")
            from ..index.embedder import Embedder

            self.embedder = Embedder(self.store.provider)

    def _lexical(self, query: str, n: int) -> list[tuple[int, float]]:
        s = np.asarray(self.store.bm25.scores(query))
        idx = np.argsort(-s)[:n]
        return [(int(i), float(s[i])) for i in idx if s[i] > 0]

    def _semantic(self, query: str, n: int) -> list[tuple[int, float]]:
        q = self.embedder.embed_query(query)
        s = self.store.embeddings @ q
        idx = np.argsort(-s)[:n]
        return [(int(i), float(s[i])) for i in idx]

    def search(self, query: str, top_k: int | None = None) -> list[dict]:
        top_k = top_k or self.cfg["top_k"]
        n = self.cfg["candidates"]  # se recuperan 50 por método y luego se fusiona/reordena: más recall antes de recortar a top_k
        if self.strategy == "lexical":
            results = self._lexical(query, n)
        elif self.strategy == "semantic":
            results = self._semantic(query, n)
        elif self.strategy == "hybrid":
            results = rrf([[i for i, _ in self._lexical(query, n)],
                           [i for i, _ in self._semantic(query, n)]], k=self.cfg["rrf_k"])
        else:
            raise ValueError(f"Estrategia desconocida: {self.strategy}")
        results = adjust_scores(results, self.store.corpus, query, self.cfg["prefer_current"],
                                self.cfg["outdated_penalty"])
        return [{**self.store.corpus[i], "score": round(s, 6), "rank": r}
                for r, (i, s) in enumerate(results[:top_k], start=1)]
