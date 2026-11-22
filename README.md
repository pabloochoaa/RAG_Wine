# RAG DOCa Rioja

Sistema de generación aumentada por recuperación (RAG) en español sobre la documentación
oficial de la **Denominación de Origen Calificada Rioja**. Responde citando el documento y la
página de los que procede cada dato, y se evalúa frente al mismo modelo (Gemini) sin recuperación.

TFM · Máster Universitario en Análisis y Visualización de Datos Masivos (UNIR) · Pablo Ochoa Ajamil

> El **porqué** de cada decisión (datos, arquitectura, evaluación) está en
> [`docs/DECISIONES.md`](docs/DECISIONES.md). Los comentarios del código explican las decisiones locales.

## Corpus

77 documentos oficiales inventariados con su vigencia en [`config/sources.yaml`](config/sources.yaml),
más 101 añadas:

| Capa | Carpeta (`data/raw/…`) | Contenido | Nº |
|---|---|---|---|
| Normativa | `normativa/pliego` | Pliego vigente (consolidado MAPA, BOE 19/10/2026), versiones AM13 (2025) y 2023, documento único, 2 resoluciones BOE | 6 |
| | `normativa/normas_campana` | Normas de campaña de vendimia 2020-2026 | 7 |
| | `normativa/oficios_circulares` | Oficios circulares 2001-2026 | 30 |
| | `normativa/etiquetado` | Requisitos mínimos y guía de etiquetado | 2 |
| | `normativa/marco_legal` | Ley 6/2015, RD 267/2017, estatutos del Consejo | 6 |
| Datos | `datos/estadisticas` | Estadísticas 2018-2025 (las de 2023 van en la memoria) | 7 |
| | `datos/memorias` | Memorias anuales 2018-2025 y resúmenes ejecutivos | 11 |
| | `datos/vinedos_singulares` | Órdenes 2019-2025 y listado consolidado | 8 |
| Divulgativa | `divulgativa/anadas` | Calificación de las 101 añadas (1925-2025), con descripción desde 1988 | 101 |

**OCR:** 22 PDF son escaneos sin capa de texto (entre ellos las normas de campaña de 2020,
2021, 2024 y 2025). Su texto está precalculado en `data/interim/ocr/` y se usa automáticamente.

## Instalación (Windows)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
copy .env.example .env          # y escribe tu GEMINI_API_KEY
```

## Ejecución

```bash
python pipelines/01_download.py --sin-web   # solo descarga lo que falte (ya está todo)
python pipelines/02_extract.py              # texto por página (capa de texto u OCR) y tablas
python pipelines/03_transform.py            # fragmentos, fichas de tablas, series y añadas
python pipelines/04_build_index.py          # BM25 + embeddings BGE-M3 (o --provider gemini)
python evaluation/questions/generar_preguntas.py
python pipelines/05_evaluate.py             # línea base vs RAG léxico / semántico / híbrido
```

Sin GPU, BGE-M3 tarda unos 15-30 min en indexar. Para probar rápido: `04_build_index.py --solo-bm25`
y `strategy: lexical` en `settings.yaml`, o `--provider gemini`.

**Consultar:**

```bash
python -m rag_rioja.app.cli                       # pregunta-respuesta con Gemini y fuentes
python -m rag_rioja.app.cli --solo-busqueda       # solo muestra los fragmentos recuperados
python -m rag_rioja.tools.series "viñedo productivo" 2024   # consulta directa de series
```

**Depurar paso a paso:** abre `notebooks/explorar_rag.ipynb`, escribe tu pregunta y sigue cada fase
(términos, candidatos léxicos y semánticos, fusión y vigencia, contexto, prompt, razonamiento de Gemini,
citas y cifras no respaldadas).

**Tests:** `pytest` (11 tests, sin red: embedder y LLM simulados).

## Estructura

```
config/            settings.yaml (parámetros) · sources.yaml (inventario y vigencia)
data/raw/          originales (no se modifican)
data/interim/      ocr/ (versionado) · text/ · tables/
data/processed/    chunks.jsonl · fichas.jsonl · series_anuales.csv
index/             corpus.jsonl · bm25.json · embeddings_<proveedor>.npy · manifest.json
src/rag_rioja/
  ingest/          download · extract_pdf (con OCR) · extract_tables · scrape_web (añadas)
  transform/       clean · chunk · metadata · tables (parser) · tables_to_fichas (fichas y series)
  index/           bm25 · embedder (BGE-M3 / Gemini) · vector_store
  retrieve/        retriever (léxico, semántico, híbrido RRF) · filters (vigencia y año)
  generate/        prompts · gemini_client · answer (RAG y línea base)
  tools/           series (consulta de series anuales)
  app/             cli
pipelines/         01-05, una fase CRISP-DM cada uno
evaluation/        questions/ (83 preguntas + generador) · metrics · run_eval · results/
docs/              DECISIONES.md
tests/
```

## Resultados preliminares

Solo recuperación con BM25 sobre las 67 preguntas con respuesta: **hit@8 = 94 %, MRR = 0,82**
(divulgativa 100 %, normativa temporal 100 %, datos 100 %, normativa del pliego 69 %). Faltan
las ejecuciones con embeddings y Gemini (requieren red y clave): `pipelines/05_evaluate.py`.
