# Conjunto de preguntas de evaluación

`preguntas.jsonl` se genera con `python evaluation/questions/generar_preguntas.py` (requiere
haber ejecutado antes `pipelines/02_extract.py` y `03_transform.py`). Las respuestas de referencia
salen del propio corpus: el script extrae el dato del texto o de las series anuales, o comprueba
que el fragmento citado aparece en el documento. Si no aparece, falla en lugar de guardar una
referencia incorrecta.

## Composición (83 preguntas)

| Tipo | Nº | Qué mide |
|---|---|---|
| `normativa` | 13 | Requisitos del pliego vigente (rendimientos, crianza, graduaciones, variedades) |
| `normativa_temporal` | 19 | El mismo dato en campañas distintas (2020-2026) y cambios del pliego (barricas: 50 → 1) |
| `datos` | 17 | Cifras de las estadísticas (superficie, producción, ventas, viñedos singulares) |
| `divulgativa` | 18 | Calificación y volumen de añadas, en lenguaje de consumidor |
| `sin_respuesta` | 16 (19 %) | Preguntas fuera del corpus o de años futuros: el sistema debe abstenerse |

Perfiles: 55 de consumidor y 28 de profesional.

## Campos

| Campo | Descripción |
|---|---|
| `pregunta` | Tal como la formularía el usuario |
| `respuesta_ref` | Respuesta de referencia verificada |
| `claves` | Datos que deben aparecer. Cada clave admite alternativas separadas por `\|` (`270,90\|270,9`). Los números van sin separador de miles |
| `claves_excluidas` | Textos que invalidan la respuesta (p. ej. "muy buena" cuando la referencia es "Buena") |
| `fuente_ids` | `id` de `config/sources.yaml` o `anada_<año>` donde está la respuesta |
| `tipo`, `perfil`, `campana`, `tiene_respuesta` | Para desglosar resultados |

Para la memoria conviene revisar a mano una muestra de las respuestas del sistema (no solo las
métricas automáticas), sobre todo en las preguntas de consumidor.
