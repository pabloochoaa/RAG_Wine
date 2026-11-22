"""Metadatos de cada documento que se copian a todos sus fragmentos.

Por qué en cada fragmento: la recuperación trabaja a nivel de fragmento, así que la
vigencia, el año y el título tienen que viajar con él. Así se puede (1) priorizar la
normativa vigente, (2) priorizar el año por el que se pregunta y (3) citar la fuente
de forma legible para alguien sin conocimientos técnicos.
"""

from __future__ import annotations

META_KEYS = (
    "capa", "tipo", "fuente", "url", "anio_datos", "anio", "campana", "version",
    "vigencia_desde", "vigencia_hasta", "vigente",
)

TIPO_LEGIBLE = {
    "pliego": "Pliego de condiciones",
    "documento_unico": "Documento único de la DOP Rioja",
    "boe_pliego": "Resolución del BOE que modifica el pliego",
    "normas_campana": "Normas de campaña de vendimia",
    "oficio_circular": "Oficio circular del Consejo Regulador",
    "etiquetado": "Normativa de etiquetado",
    "marco_legal": "Marco legal",
    "vinedos_singulares": "Viñedos singulares",
    "estadisticas": "Estadísticas anuales",
    "memoria": "Memoria anual",
    "calificacion_anadas": "Calificación de añadas",
}


def doc_metadata(src: dict) -> dict:
    meta = {k: src[k] for k in META_KEYS if k in src}
    meta["doc_id"] = src["id"]
    meta["titulo"] = titulo(src)
    meta["anio_ref"] = reference_year(src)
    return meta


def reference_year(src: dict) -> int | None:
    """Año al que se refiere el contenido (campaña > año de datos > año del documento)."""
    for k in ("campana", "anio_datos", "anio"):
        if src.get(k):
            return int(src[k])
    return None


def titulo(src: dict) -> str:
    base = TIPO_LEGIBLE.get(src.get("tipo"), src.get("tipo", "Documento"))
    if src.get("tipo") == "pliego":
        estado = "vigente" if src.get("vigente") else f"versión histórica {src.get('vigencia_desde', '')[:7]}"
        return f"{base} ({estado})"
    if src.get("tipo") == "oficio_circular":
        # El nombre de fichero lleva el número del oficio: 2026_OC-7_traslado... -> "Oficio circular 7/2026"
        parts = src["id"].split("_")
        if len(parts) > 2 and parts[1] == "oc":
            return f"Oficio circular {parts[2]}/{parts[0]} del Consejo Regulador"
    year = reference_year(src)
    return f"{base}" + (f" ({year})" if year else "")
