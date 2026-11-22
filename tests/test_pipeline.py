"""Tests de extremo a extremo sin red: recuperador híbrido y pipeline RAG con un embedder
y un LLM simulados. Comprueban el "cableado" (fusión, vigencia, citas -> fuentes) sin
depender de descargar BGE-M3 ni de la API de Gemini.
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from rag_rioja.generate.answer import RAGPipeline  # noqa: E402
from rag_rioja.index.bm25 import BM25  # noqa: E402
from rag_rioja.ingest.scrape_web import parse_vintage  # noqa: E402
from rag_rioja.retrieve.retriever import Retriever  # noqa: E402
from rag_rioja.transform.tables import parse_table  # noqa: E402

CORPUS = [
    {"doc_id": "normas_2022", "titulo": "Normas de campaña (2022)", "capa": "normativa", "vigente": False,
     "anio_ref": 2022, "texto": "Rendimiento máximo amparable 6.175 kg por hectárea para tintas.", "pagina_inicio": 3},
    {"doc_id": "normas_2026", "titulo": "Normas de campaña (2026)", "capa": "normativa", "vigente": True,
     "anio_ref": 2026, "texto": "Rendimiento máximo amparable 5.850 kg por hectárea para tintas.", "pagina_inicio": 2},
    {"doc_id": "memoria_2024", "titulo": "Memoria anual (2024)", "capa": "datos", "vigente": None,
     "anio_ref": 2024, "texto": "Las exportaciones al Reino Unido crecieron.", "pagina_inicio": 40},
]


class FakeStore:
    def __init__(self):
        self.corpus = CORPUS
        self.bm25 = BM25().fit([c["titulo"] + " " + c["texto"] for c in CORPUS])
        self.embeddings = np.eye(3, dtype=np.float32)  # un eje por documento
        self.provider = "fake"


class FakeEmbedder:
    def embed_query(self, q):  # "dirige" la pregunta hacia el documento que menciona
        v = np.zeros(3, dtype=np.float32)
        v[0 if "2022" in q else 2 if "export" in q else 1] = 1
        return v


class FakeLLM:
    def generate(self, system, user):
        assert "CONTEXTO" in user and "[1]" in user
        return "El máximo es de 5.850 kg/ha [1]."


def make_retriever(strategy):
    r = Retriever.__new__(Retriever)  # evita cargar el índice real y el modelo
    r.cfg = {"top_k": 2, "candidates": 3, "rrf_k": 60, "prefer_current": True, "outdated_penalty": 0.5}
    r.strategy, r.store, r.embedder = strategy, FakeStore(), FakeEmbedder()
    return r


def test_hibrido_prioriza_vigente_sin_anio():
    res = make_retriever("hybrid").search("rendimiento máximo amparable tintas")
    assert res[0]["doc_id"] == "normas_2026"


def test_hibrido_respeta_anio_preguntado():
    res = make_retriever("hybrid").search("rendimiento máximo amparable tintas en 2022")
    assert res[0]["doc_id"] == "normas_2022"


def test_pipeline_devuelve_fuentes_citadas():
    out = RAGPipeline(retriever=make_retriever("hybrid"), llm=FakeLLM()).answer("rendimiento tintas")
    assert out["fuentes_citadas"][0]["doc_id"] == "normas_2026"
    assert out["fuentes_citadas"][0]["pagina"] == 2


def test_parse_table_cabecera_multifila_y_bloques():
    rows = [["2. PRODUCCIÓN DE UVA", "", "", ""],
            ["", "", "PRODUCCIÓN kg", ""],
            ["COMUNIDAD", "", "TINTA", "BLANCA"],
            ["LA RIOJA", "TOTAL", "127.640.007", "25.778.497"],
            ["", "AMPARABLE", "127.297.812", "25.734.681"]]
    title, rec = parse_table(rows)
    assert title.startswith("2.")
    assert rec[1][0] == "LA RIOJA - AMPARABLE"
    assert rec[1][1][0] == ("PRODUCCIÓN kg TINTA", "127.297.812")


def test_parse_vintage():
    html = ("<main><p>Añadas</p><p>Cosecha 2019</p><p>Clasificación</p><p>Excelente</p>"
            "<p>Vino calificado / Millones de litros</p><p>267,27</p><p>Una gran añada.</p>"
            "<p>Otras añadas</p><p>Cosecha 2025</p></main>")
    v = parse_vintage(2019, html, "u")
    assert v["calificacion"] == "Excelente"
    assert v["volumenes"]["vino_calificado_mill_litros"] == 267.27
    assert v["texto"] == "Una gran añada."
