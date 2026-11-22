"""Pipeline completo: recuperar -> generar -> devolver respuesta con sus fuentes."""

from __future__ import annotations

import re

from ..retrieve.retriever import Retriever
from .gemini_client import GeminiClient
from .prompts import SYSTEM_BASELINE, SYSTEM_RAG, build_user_prompt


def _source(c: dict, n: int) -> dict:
    return {"n": n, "doc_id": c.get("doc_id"), "titulo": c.get("titulo"), "pagina": c.get("pagina_inicio"),
            "url": c.get("url"), "vigente": c.get("vigente"), "chunk_id": c.get("chunk_id")}


class RAGPipeline:
    def __init__(self, strategy: str | None = None, retriever: Retriever | None = None,
                 llm: GeminiClient | None = None):
        self.retriever = retriever or Retriever(strategy)
        self.llm = llm or GeminiClient()

    def answer(self, question: str, top_k: int | None = None) -> dict:
        chunks = self.retriever.search(question, top_k)
        text = self.llm.generate(SYSTEM_RAG, build_user_prompt(question, chunks))
        # Se extraen las citas [n] del texto para devolver documento, página y URL de cada una:
        # así la trazabilidad no depende de que el modelo copie bien el nombre del documento
        cited = sorted({int(n) for grupo in re.findall(r"\[([\d,\s]+)\]", text)   # [2] y también [1, 3]
                        for n in re.findall(r"\d+", grupo) if 0 < int(n) <= len(chunks)})
        return {
            "pregunta": question,
            "respuesta": text,
            "estrategia": self.retriever.strategy,
            "fuentes_citadas": [_source(chunks[n - 1], n) for n in cited],
            "contexto": [_source(c, i) | {"texto": c["texto"], "score": c["score"]}
                         for i, c in enumerate(chunks, start=1)],
        }


class BaselineLLM:
    """Mismo modelo sin recuperación: línea base de la comparación del TFM."""

    def __init__(self, llm: GeminiClient | None = None):
        self.llm = llm or GeminiClient()

    def answer(self, question: str) -> dict:
        return {"pregunta": question, "respuesta": self.llm.generate(SYSTEM_BASELINE, question),
                "estrategia": "sin_recuperacion", "fuentes_citadas": [], "contexto": []}
