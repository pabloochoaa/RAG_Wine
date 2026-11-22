# Decisiones de diseño del sistema RAG DOCa Rioja

Este documento recoge **por qué** se ha hecho cada cosa: tanto lo que no cabe en un comentario
de código como lo que se decidió sobre los datos. Está ordenado por las fases de CRISP-DM y
pensado como base del capítulo 5 de la memoria («Diseño e implementación»).

---

## 1. Comprensión y selección de los datos

### 1.1 Corpus: solo fuentes oficiales, en tres capas
| Capa | Qué contiene | Por qué |
|---|---|---|
| Normativa | Pliego (3 versiones), documento único, 2 resoluciones del BOE, normas de campaña 2020-2026, 30 oficios circulares, etiquetado, Ley 6/2015, RD 267/2017, estatutos | Es lo que un LLM no conoce o conoce desactualizado, y lo que el usuario profesional necesita con exactitud |
| Datos | Estadísticas 2018-2025, memorias 2018-2025, viñedos singulares | Cifras que cambian cada año: miden la «actualidad» de las respuestas |
| Divulgativa | 101 calificaciones de añadas (1925-2025) con descripción desde 1988 | Preguntas típicas de un consumidor, en lenguaje llano |

**Descartado:** prensa (Vinetur, nuevecuatrouno…) y webs de bodegas. Rompen la trazabilidad
«oficial», tienen derechos de terceros y a veces contradicen a la fuente. La prensa se usó
solo para *encontrar* cambios normativos con los que redactar preguntas de evaluación.

### 1.2 Versiones históricas: se conservan, no se sustituyen
Se guardan el pliego de 2023, el AM13 (oct. 2025) y el consolidado vigente (oct. 2026), y
las normas de campaña de siete años. **Por qué:** el TFM mide si el sistema responde con la
información *vigente*. Eso solo se puede evaluar si el corpus contiene también la que ya no lo
está (p. ej. barricas mínimas para crianza: 50 en el AM13, 1 desde el BOE de 19/10/2026;
rendimiento de tintas: 6.175 kg/ha en 2021-2022, 5.850 kg/ha desde 2023).

### 1.3 Hallazgos sobre los datos que condicionaron el diseño
- **22 de los 73 PDF iniciales no tienen capa de texto** (escaneos o imágenes firmadas), entre
  ellos las normas de campaña de 2020, 2021, 2024 y 2025. Sin OCR, el sistema no habría visto
  los rendimientos de esas campañas. → OCR con Tesseract (§2.2).
- **El pliego que se creía vigente (AM13) no lo era**: el BOE de 19/10/2026 lo modificó. La
  versión consolidada del MAPA ya incluye el cambio y es la que se marca como vigente.
- **La web de añadas solo muestra 25 de 101** sin JavaScript. → Se recorre la URL de cada cosecha.
- **El año de publicación no coincide con el de los datos**: la memoria de 2024 se publica en
  2025, y algún PDF titulado «Statistics 2023» contiene datos de 2022. → Campos separados
  `anio_datos` / `fecha_publicacion_web` en `sources.yaml`.

### 1.4 `config/sources.yaml` como inventario único
Cada documento tiene id, ruta, URL, capa, tipo, año de referencia y vigencia
(`vigencia_desde`, `vigencia_hasta`, `vigente`). **Por qué:** es la fuente de verdad del corpus.
De ahí salen la descarga, los metadatos de cada fragmento y la tabla de fuentes de la memoria
(§6.2). Los ficheros que haya en `data/raw` pero no estén en el inventario se ignoran.

---

## 2. Preparación de los datos (ingesta y transformación)

### 2.1 Extracción de texto: pypdf + pdfplumber
- **pypdf** para el texto corrido: es Python puro, rápido y sin dependencias del sistema (importa
  porque el equipo de desarrollo es Windows).
- **pdfplumber** solo para las tablas de estadísticas: conoce la posición de cada celda.
- **Descartado PyMuPDF:** es más rápido, pero su licencia AGPL complica la reutilización del código.

### 2.2 OCR precalculado y versionado
Las páginas con menos de 200 caracteres se tratan como escaneadas (una página de texto normal
tiene ~2.000). Su OCR (Tesseract, español, 300 ppp) se guarda en `data/interim/ocr/` y **se
versiona en git**. **Por qué:** cuesta ~15 minutos, el resultado no cambia, y así nadie necesita
instalar Tesseract para reproducir el sistema. Con `run_ocr_if_missing: true` se puede regenerar.

### 2.3 Fragmentación por párrafos (~1.200 caracteres, solapamiento 200)
Un corte a tamaño fijo puede separar «5.850 kg» de «por hectárea para tintas». Agrupar párrafos
hasta ~1.200 caracteres (~300 tokens) da contexto suficiente y permite pasar 8 fragmentos al
modelo con holgura. Se detectan las cabeceras («5. RENDIMIENTO MÁXIMO.», «Artículo 12») para
guardar la sección de cada fragmento. Se eliminan las cabeceras y pies repetidos en más de la
mitad de las páginas, porque contaminan BM25 y acercan entre sí todos los embeddings de un documento.

### 2.4 Metadatos en cada fragmento
Título legible, tipo, año de referencia, vigencia, página y URL viajan con cada fragmento.
Así se puede priorizar lo vigente o el año preguntado (§3.3) y citar «Normas de campaña de
vendimia (2026), pág. 2» en vez de un nombre de fichero.

### 2.5 Tablas → fichas de texto
Las tablas del Consejo tienen cabeceras de 2-3 filas con celdas combinadas, bloques repetidos
en paralelo (tres columnas de municipios) y etiquetas que se escriben una sola vez.
`transform/tables.py` reconstruye la cabecera real de cada columna, separa los bloques y
arrastra la etiqueta. Cada fila se convierte en una frase («Estadísticas anuales (2025) ·
5-A. Distribución por localidades · HARO: hectáreas tintas 1.030,19…»). **Por qué texto y no
SQL:** el recuperador y el LLM ya trabajan con texto, y así las cifras se citan con su página
igual que un párrafo.

### 2.6 Series anuales limpias
De las tablas 1-A/1-B («Evolución de la vitivinicultura») y 18 («Evolución de la
comercialización») se construye `series_anuales.csv` (17 indicadores, 400 datos). Si dos
publicaciones dan el mismo dato, gana la más reciente, porque el Consejo revisa las cifras.
Cada dato genera una ficha propia con su año, que es lo que mejor responde preguntas del
tipo «¿cuántas hectáreas había en 2024?». También sirve para los gráficos de la memoria.

### 2.7 Añadas: ficha corta + descripción
La calificación va en una ficha corta propia. Si estuviera solo al principio de un texto de
3.000 caracteres sobre el clima de ese año, quedaría diluida en el embedding.

---

## 3. Modelado (arquitectura)

### 3.1 Embeddings: BGE-M3 local, Gemini como alternativa
BGE-M3 es multilingüe, acepta hasta 8.192 tokens y destaca en recuperación (Chen et al., 2024).
**Frente a multilingual-e5 (proyecto de referencia):** el límite de 512 tokens obligaba a
trocear con *stride*, y e5 necesita prefijos query/passage. Gemini (`gemini-embedding-001`)
queda configurable para equipos sin GPU o para comparar.

### 3.2 Almacén vectorial: NumPy en disco
Con ~7.000 elementos, una búsqueda exacta (producto matricial) tarda milisegundos. **Descartados**
FAISS, Chroma o Qdrant: añaden dependencias y un servicio sin aportar nada a esta escala, y
complicarían la reproducción por el tribunal. Si el corpus creciera 100 veces, `VectorStore` se
podría cambiar por FAISS sin tocar el resto.

### 3.3 Recuperación: léxica, semántica e híbrida (RRF)
- **BM25 propio** (60 líneas): permite controlar la tokenización. «5.850» = «5850», sin tildes
  y con *stopwords* en español. Las preguntas normativas tienen muchos números y términos
  exactos («Oficio 7/2026»), donde lo léxico suele superar a lo semántico.
- **Semántica:** capta paráfrasis («¿cuánta uva se puede coger?» ↔ «producción máxima amparable»).
- **Híbrida con Reciprocal Rank Fusion** (k=60, Cormack et al., 2009): las puntuaciones de
  BM25 y del coseno no son comparables, y RRF solo usa posiciones.
- Las tres comparten interfaz para compararlas en la evaluación en lugar de elegir una a priori.

### 3.4 Vigencia: reordenar, no filtrar
Sin año en la pregunta, la normativa no vigente pesa ×0,5. Con año, los fragmentos de ese
año pesan ×1,5. **Por qué no un filtro duro:** quitaría contexto útil («en 2022 era 6.175 kg/ha»)
y fallaría con preguntas comparativas.

### 3.5 Generación: Gemini 2.5 Flash, temperatura 0
Es el modelo del proyecto de referencia, rápido y barato. Temperatura 0 hace las respuestas
deterministas, y por tanto la evaluación reproducible. El prompt obliga a usar solo el
contexto, citar `[n]`, abstenerse si no hay dato, distinguir lo vigente y explicar los
términos técnicos. **La línea base** es el mismo modelo con un prompt neutro: así la diferencia
medida se debe a la recuperación y no a otras instrucciones.

### 3.6 Trazabilidad
El código extrae las citas `[n]` de la respuesta y devuelve documento, página, URL y si está
vigente. No se depende de que el modelo copie bien el nombre del documento.

---

## 4. Evaluación

- **83 preguntas generadas desde el corpus** (`generar_preguntas.py`): cada referencia sale del
  documento o se comprueba contra él. Tipos: normativa (13), normativa temporal (19), datos (17),
  divulgativa (18) y sin respuesta (16, el 19 %). Perfiles: consumidor (55) y profesional (28).
- **Métricas automáticas:** exactitud (claves con alternativas y claves excluidas, para que
  «buena» no acierte con «muy buena»), abstención, alucinación, trazabilidad, hit@k y MRR.
  **RAGAs** (fidelidad y relevancia) es opcional, porque necesita un LLM juez y tiene coste.
- **Comparación:** línea base frente a RAG léxico, semántico e híbrido. Cada experimento guarda
  sus respuestas y una copia de `settings.yaml`.
- **Resultado preliminar** (solo recuperación, BM25, 67 preguntas con respuesta): hit@8 = 94 %,
  MRR = 0,82. Los 4 fallos son preguntas parafraseadas del pliego («¿hasta cuánto puede subir
  el rendimiento…?» frente a «sin que pueda superar, al alza, 8.125 kg»): es el caso en el que
  la recuperación semántica e híbrida deberían mejorar a BM25, y por eso conviene compararlas.
- **Referencias con varias fuentes válidas:** el documento único repite datos del pliego y cada
  cifra estadística aparece en varias publicaciones. El generador añade como fuente válida todo
  documento que contiene el dato exacto, para no penalizar al recuperador por encontrar otra
  fuente correcta.

---

## 5. Ingeniería y reproducibilidad

- **Pipelines numerados (01-05):** uno por fase. Cualquiera reproduce el sistema ejecutándolos en orden.
- **`settings.yaml`:** todos los parámetros (tamaños, top-k, pesos, modelos) en un sitio y fuera del código.
- **Secretos solo en `.env`**, que git ignora. El proyecto de referencia tenía un token de Hugging Face
  en el código; aquí no se copió.
- **Tests sin red** (`pytest`, 11 tests): embedder y LLM simulados para probar el «cableado».
- **Cortesía con los servidores:** pausas entre peticiones y User-Agent identificado.

## 6. Limitaciones conocidas y líneas futuras

1. **Tablas complejas:** las de exportación por país o variedades por comunidad pueden necesitar
   reglas específicas. Revisar las fichas más consultadas.
2. **OCR:** Tesseract confunde a veces «I/l/!» en siglas (D.N.I.). No afecta a las cifras revisadas.
3. **Preguntas de agregación** («¿cuánto creció…?»): `tools/series.py` las resuelve; el siguiente
   paso es exponerlo como *function calling* de Gemini.
4. **Actualización:** las normas de campaña y los oficios cambian cada año. `01_download.py` y
   `sources.yaml` permiten añadirlos, pero la vigencia se marca a mano.
5. **Re-ranking con cross-encoder** (p. ej. bge-reranker-v2-m3): mejora habitual, pendiente de comparar.
