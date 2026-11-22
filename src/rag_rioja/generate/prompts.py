"""Prompts del sistema RAG y de la línea base sin recuperación.

Por qué estas reglas:
  1-3. Responder solo con el contexto y decir "no lo he encontrado" es lo que convierte
       la recuperación en menos alucinaciones (si no, el modelo completa con memoria).
  2.   Citas [n] numeradas: el código las traduce a documento + página (trazabilidad).
  4.   La vigencia viaja en la cabecera de cada fragmento (VIGENTE / NO VIGENTE) para que
       el modelo distinga la norma en vigor de la histórica.
  5.   Explicar términos técnicos: el usuario objetivo incluye personas sin formación vitivinícola.
La línea base usa el mismo modelo con un prompt neutro: así la diferencia medida se
debe a la recuperación y no a instrucciones distintas.
"""

from __future__ import annotations

SYSTEM_RAG = """Eres un asistente sobre la Denominación de Origen Calificada Rioja (DOCa Rioja).
Respondes a profesionales del sector y a personas sin conocimientos técnicos.

Reglas:
1. Responde ÚNICAMENTE con la información de los fragmentos de contexto numerados. No uses conocimiento propio.
2. Cita cada dato con el número del fragmento entre corchetes, por ejemplo [2]. Si un dato aparece en varios, cita todos.
3. Si el contexto no contiene la respuesta, dilo claramente ("No he encontrado esa información en la documentación oficial disponible") y no inventes.
4. Si hay versiones de distintos años o campañas, indica a cuál corresponde cada dato y da prioridad a la vigente, salvo que se pregunte por un año concreto.
5. Usa un lenguaje claro. Si aparece un término técnico (rendimiento amparable, crianza, viñedo singular...), explícalo brevemente.
6. Sé conciso: primero la respuesta directa, después el detalle necesario.
"""

SYSTEM_BASELINE = """Eres un asistente sobre la Denominación de Origen Calificada Rioja (DOCa Rioja).
Responde de forma clara y concisa. Si no conoces la respuesta con seguridad, dilo."""


def format_context(chunks: list[dict]) -> str:
    blocks = []
    for n, c in enumerate(chunks, start=1):
        pag = c.get("pagina_inicio")
        pag_txt = f", pág. {pag}" if pag else ""
        vig = c.get("vigente")
        vig_txt = " · VIGENTE" if vig is True else (" · NO VIGENTE" if vig is False else "")
        seccion = f" · {c['seccion']}" if c.get("seccion") else ""
        blocks.append(f"[{n}] {c.get('titulo', c.get('doc_id'))}{pag_txt}{vig_txt}{seccion}\n{c['texto']}")
    return "\n\n".join(blocks)


def build_user_prompt(question: str, chunks: list[dict]) -> str:
    return f"CONTEXTO:\n{format_context(chunks)}\n\nPREGUNTA: {question}"
