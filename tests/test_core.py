"""Tests rápidos sin red ni modelos: tokenización, BM25, fragmentación, filtros y métricas."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from evaluation.metrics import abstencion, exactitud, score_retrieval  # noqa: E402
from rag_rioja.index.bm25 import BM25, tokenize  # noqa: E402
from rag_rioja.retrieve.filters import adjust_scores, years_in  # noqa: E402
from rag_rioja.retrieve.retriever import rrf  # noqa: E402
from rag_rioja.transform.chunk import chunk_paragraphs  # noqa: E402


def test_tokenize_numeros_y_tildes():
    assert "5850" in tokenize("un máximo de 5.850 kg/ha")
    assert "vinedo" in tokenize("Viñedo singular")


def test_bm25_prioriza_documento_relevante():
    m = BM25().fit(["normas de campaña rendimiento 5.850 kg tintas", "memoria anual exportaciones Reino Unido"])
    s = m.scores("rendimiento uva tinta 5850")
    assert s[0] > s[1]


def test_chunk_respeta_tamano_y_paginas():
    paras = [{"texto": "Frase de prueba. " * 40, "pagina": 1, "seccion": "1. OBJETO"},
             {"texto": "Otra frase. " * 40, "pagina": 2, "seccion": "2. ALCANCE"}]
    chunks = chunk_paragraphs(paras, max_chars=500, overlap=50, min_chars=100)
    assert all(len(c["texto"]) <= 560 for c in chunks)
    assert chunks[0]["pagina_inicio"] == 1 and chunks[-1]["pagina_fin"] == 2


def test_filtros_vigencia_y_anio():
    corpus = [{"capa": "normativa", "vigente": False, "anio_ref": 2022},
              {"capa": "normativa", "vigente": True, "anio_ref": 2026}]
    assert years_in("campaña 2022") == {2022}
    sin_anio = adjust_scores([(0, 1.0), (1, 0.9)], corpus, "rendimiento tintas")
    assert sin_anio[0][0] == 1                       # gana la vigente
    con_anio = adjust_scores([(0, 0.9), (1, 1.0)], corpus, "rendimiento en 2022")
    assert con_anio[0][0] == 0                       # gana la del año preguntado


def test_rrf():
    fused = rrf([[1, 2, 3], [3, 1, 2]])
    assert fused[0][0] == 1


def test_metricas():
    assert exactitud("El máximo es de 5.850 kg por hectárea", ["5850"])
    assert not exactitud("La producción máxima es 6.500 kg", ["65"])
    assert exactitud("Será del 65 % para viñedo singular", ["65"])
    assert abstencion("No he encontrado esa información en la documentación oficial")
    assert score_retrieval({"fuente_ids": ["b"]}, [{"doc_id": "a"}, {"doc_id": "b"}])["mrr"] == 0.5
