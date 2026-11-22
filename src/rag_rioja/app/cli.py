"""Consulta interactiva por terminal.

Uso (tras `pip install -e .` en la raíz del proyecto):
    python -m rag_rioja.app.cli                 # estrategia de settings.yaml
    python -m rag_rioja.app.cli --strategy lexical
    python -m rag_rioja.app.cli --solo-busqueda # muestra fragmentos, sin llamar a Gemini
"""

from __future__ import annotations

import argparse

from ..retrieve.retriever import Retriever


def main() -> None:
    ap = argparse.ArgumentParser(description="Asistente DOCa Rioja (RAG)")
    ap.add_argument("--strategy", choices=["lexical", "semantic", "hybrid"])
    ap.add_argument("--top-k", type=int)
    ap.add_argument("--solo-busqueda", action="store_true")
    args = ap.parse_args()

    retriever = Retriever(args.strategy)
    pipeline = None
    if not args.solo_busqueda:
        from ..generate.answer import RAGPipeline

        pipeline = RAGPipeline(retriever=retriever)

    print(f"Asistente DOCa Rioja ({retriever.strategy}). Escribe 'salir' para terminar.\n")
    while True:
        q = input("Pregunta: ").strip()
        if q.lower() in {"salir", "exit", "quit"}:
            break
        if not q:
            continue
        if pipeline is None:
            for c in retriever.search(q, args.top_k):
                print(f"\n[{c['rank']}] {c['titulo']} · pág. {c.get('pagina_inicio')} · score {c['score']:.4f}")
                print(c["texto"][:400] + ("..." if len(c["texto"]) > 400 else ""))
            print()
            continue
        r = pipeline.answer(q, args.top_k)
        print(f"\n{r['respuesta']}\n\nFuentes:")
        for s in r["fuentes_citadas"]:
            print(f"  [{s['n']}] {s['titulo']}, pág. {s['pagina']} — {s['url']}")
        print()


if __name__ == "__main__":
    main()
