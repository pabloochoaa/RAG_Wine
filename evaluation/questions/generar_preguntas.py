"""Genera evaluation/questions/preguntas.jsonl a partir de datos verificados del corpus.

Por qué un generador y no un fichero escrito a mano: cada respuesta de referencia sale
del propio documento (texto extraído, series anuales o fichas de añadas), así que es
verificable y reproducible. Si se regenera el corpus, se regeneran las preguntas.
Las preguntas "manuales" (pliego, temporales, sin respuesta) se comprueban con
`check()` contra el texto: si el dato no aparece, el script falla en lugar de
guardar una referencia incorrecta.

Uso:  python evaluation/questions/generar_preguntas.py
"""

from __future__ import annotations

import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT = ROOT / "data/interim/text"
OUT = Path(__file__).parent / "preguntas.jsonl"
random.seed(42)  # muestreo reproducible de años


def alt(v: str) -> str:
    """'270,90' -> '270,90|270,9': acepta la cifra con o sin el cero final."""
    v = v.replace(".", "")
    return f"{v}|{v.rstrip('0').rstrip(',')}" if "," in v and v.endswith("0") else v


def text(doc_id: str) -> str:
    d = json.loads((TEXT / f"{doc_id}.json").read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", " ".join(p["texto"] for p in d["paginas"]))


def check(doc_id: str, fragment: str) -> None:
    if fragment not in text(doc_id):
        raise AssertionError(f"'{fragment}' no aparece en {doc_id}: revisa la pregunta")


Q: list[dict] = []


def add(pregunta, ref, claves, fuentes, tipo, perfil, campana=None, tiene=True, excluidas=None):
    Q.append({"id": f"q{len(Q) + 1:03d}", "pregunta": pregunta, "respuesta_ref": ref, "claves": claves,
              "claves_excluidas": excluidas or [], "fuente_ids": fuentes, "tipo": tipo, "perfil": perfil,
              "campana": campana, "tiene_respuesta": tiene})


# 1) Normas de campaña 2020-2026: rendimientos y transformación (datos que cambian cada año)
for y in range(2020, 2027):
    doc = next(p.stem for p in TEXT.glob(f"{y}_normas_campana_*.json"))
    t = text(doc)
    m = re.search(r"producci[oó]n m[aá]xima amparable por hect[aá]rea productiva,? ser[aá] de ([\d.]+) kg de uva por "
                  r"hect[aá]rea para las variedades tintas y de ([\d.]+) kg", t, re.I)
    tr = re.search(r"transformaci[oó]n amparable de uva en vino para esta campa[ñn]a ser[aá] (?:el|del) ?([\d,]+) ?%", t, re.I)
    tin, bla = m.groups()
    add(f"¿Cuál fue el rendimiento máximo amparable para uva tinta en la campaña {y}?", f"{tin} kg/ha.",
        [tin.replace(".", "")], [doc], "normativa_temporal", "profesional", y)
    add(f"En la vendimia de {y}, ¿cuántos kilos de uva blanca por hectárea se podían amparar?", f"{bla} kg/ha.",
        [bla.replace(".", "")], [doc], "normativa_temporal", "consumidor", y)
    if y in (2022, 2024, 2026):
        add(f"¿Qué rendimiento de transformación de uva en vino se fijó para la campaña {y}?",
            f"{tr.group(1)} % (con excepciones para blancos, viñedo singular y espumosos).",
            [tr.group(1)], [doc], "normativa_temporal", "profesional", y)

# 2) Pliego de condiciones vigente (comprobado contra el texto)
P = "2026_10_pliego_condiciones_mapa_vigente"
PL = [P, "2025_10_pliego_condiciones_am13", "2023_06_pliego_condiciones"]
manual = [
    ("Según el pliego de condiciones, ¿cuál es la producción máxima admitida por hectárea para variedades tintas?",
     "6.500 kg/ha (45,5 hl).", ["6500"], PL, "6.500 kg de uva", "profesional"),
    ("¿Y para las variedades blancas, cuál es la producción máxima admitida según el pliego?",
     "9.000 kg/ha (63 hl).", ["9000"], PL, "9.000 kg", "profesional"),
    ("¿Hasta cuánto puede subir el Consejo Regulador el rendimiento de uva tinta en un año concreto?",
     "Hasta 8.125 kg/ha para tintas (11.250 kg/ha para blancas).", ["8125"], [P], "8.125 kg por hectárea", "profesional"),
    ("¿Qué edad mínima tiene que tener un viñedo para ser viñedo singular?", "35 años.", ["35"], PL,
     "edad mínima de 35 años", "consumidor"),
    ("¿Qué graduación alcohólica mínima tiene que tener un tinto Crianza?", "11,5 % vol.", ["11,5"], [P],
     "graduación adquirida mínima de 11,5% vol., en el caso de los tintos", "consumidor"),
    ("¿Qué graduación mínima se exige a un tinto Reserva o Gran Reserva?", "12 % vol.", ["12"], [P],
     "Viñedo Singular deberán alcanzar una graduación adquirida mínima de 12% vol.", "consumidor"),
    ("¿Cuánto tiempo tiene que envejecer un vino tinto para llevar la indicación Crianza?",
     "Al menos dos años naturales, con un mínimo de un año en barrica de roble.", ["dos años"], [P],
     "durante, al menos, dos años naturales en el caso de los vinos tintos", "consumidor"),
    ("¿Cuánto tiempo mínimo de envejecimiento total exige el pliego para un tinto Reserva?",
     "36 meses, con al menos 12 en barrica y 6 en botella.", ["36|treinta y seis"], [P],
     "período total de treinta y seis meses", "consumidor"),
    ("¿Cuánto tiempo pasa como mínimo en barrica un tinto Gran Reserva?",
     "24 meses en barrica dentro de un total de 60 meses.", ["24|veinticuatro"], [P],
     "crianza en barrica de roble de veinticuatro meses", "consumidor"),
    ("¿Qué tamaño tienen las barricas de roble que se usan en la crianza en Rioja?", "Unos 225 litros.", ["225"], [P],
     "barrica de roble de 225 litros", "consumidor"),
    ("¿Qué grado alcohólico natural mínimo debe tener la uva tinta para elaborar vino protegido?", "11 % vol.",
     ["11"], [P], "natural mínimo de 11 % vol. para las uvas tintas", "profesional"),
    ("¿Cuántas barricas como mínimo debe tener una bodega para hacer crianza de vino de Rioja?",
     "Una barrica de 225 litros (desde la modificación del pliego publicada en el BOE el 19/10/2026; antes se exigían 50).",
     ["una barrica|1 barrica"], [P, "boe_a_2026_21760_modif_pliego"], "como mínimo, de una barrica de roble", "profesional"),
    ("¿Está autorizada la variedad Verdejo en la DOCa Rioja?", "Sí, es una de las variedades blancas autorizadas.",
     ["verdejo"], [P], "Verdejo", "consumidor"),
]
# El documento único resume el pliego: si contiene el dato, también es una fuente válida
EN_DOC_UNICO = {"viñedo singular?": "35 años", "tinto Crianza": "11,5", "Reserva o Gran Reserva": "12%", "Verdejo": "Verdejo"}
for preg, ref, claves, fuentes, frag, perfil in manual:
    check(P, frag)
    for marca, dato in EN_DOC_UNICO.items():
        if marca in preg and dato in text("documento_unico_mapa"):
            fuentes = fuentes + ["documento_unico_mapa"]
    tipo = "normativa_temporal" if "barricas como mínimo" in preg else "normativa"
    add(preg, ref, claves, fuentes, tipo, perfil)
check("2025_10_pliego_condiciones_am13", "un mínimo de 50 barricas")
add("Antes de octubre de 2026, ¿cuántas barricas exigía el pliego a una bodega de crianza?",
    "Un mínimo de 50 barricas de 225 l, con existencias mínimas de 225 hl en envejecimiento.", ["50"],
    ["2025_10_pliego_condiciones_am13", "boe_a_2026_21760_modif_pliego"], "normativa_temporal", "profesional", 2025)

# 3) Viñedos singulares (listado consolidado)
VS = "listado_vinedos_singulares_2019_2025"
check(VS, "TOTAL 268,7499")
add("¿Cuántas hectáreas suman los viñedos singulares reconocidos entre 2019 y 2025?", "268,75 ha.",
    ["268,75|268,7499|268,7"], [VS], "datos", "profesional")
check(VS, "SUPERFICIE VIÑEDOS SINGULARES RECONOCIDOS 2019 158,5569")
add("¿Qué superficie de viñedos singulares se reconoció en 2019, el primer año?", "158,56 ha.",
    ["158,56|158,5569"], [VS], "datos", "profesional", 2019)
add("¿Qué rendimiento máximo de uva tinta se permite en un viñedo singular?", "5.000 kg/ha.", ["5000"], PL,
    "normativa", "profesional")

# 4) Series anuales (estadísticas): superficie, producción, ventas
series = list(csv.DictReader(open(ROOT / "data/processed/series_anuales.csv", encoding="utf-8")))
pick = {
    "SUPERFICIE DE VIÑEDO PRODUCTIVO (hectáreas)": ("¿Cuántas hectáreas de viñedo productivo tenía la DOCa Rioja en {y}?", "ha", [2018, 2021, 2024, 2025]),
    "SUPERFICIE DE VIÑEDO INSCRITO (hectáreas)": ("¿Cuál era la superficie de viñedo inscrito en Rioja en {y}?", "ha", [2020, 2025]),
    "PRODUCCIÓN AMPARADA (millones de litros)": ("¿Cuántos millones de litros de vino amparado se produjeron en {y}?", "millones de litros", [2019, 2022, 2025]),
    "COMERCIALIZACIÓN (millones de litros) - TOTAL VENTAS": ("¿Cuántos millones de litros de vino de Rioja se vendieron en total en {y}?", "millones de litros", [2015, 2023, 2025]),
    "COMERCIALIZACIÓN (millones de litros) - MERCADO EXTERIOR": ("¿Cuántos millones de litros de Rioja se exportaron en {y}?", "millones de litros", [2020, 2024]),
    "NÚMERO DE BODEGAS EMBOTELLADORAS": ("¿Cuántas bodegas embotelladoras había en la DOCa Rioja en {y}?", "bodegas", [2025]),
}
for ind, (tpl, unidad, years) in pick.items():
    for y in years:
        r = next((s for s in series if s["indicador"] == ind and int(s["anio"]) == y), None)
        if r is None:
            continue
        v = r["valor_texto"]
        # Fuentes válidas: cualquier publicación estadística o memoria que contenga la cifra exacta
        fuentes = [r["doc_id"]] + [p.stem for p in TEXT.glob("*.json")
                                   if p.stem.startswith(("estadisticas_", "memoria_")) and p.stem != r["doc_id"] and v in text(p.stem)]
        add(tpl.format(y=y), f"{v} {unidad}.", [alt(v)], fuentes, "datos",
            random.choice(["consumidor", "profesional"]), y)

# 5) Añadas (capa divulgativa): calificación y volumen calificado
anadas = {int(p.stem): json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "data/raw/divulgativa/anadas").glob("[12]*.json")}
for y in [2025, 2024, 2023, 2019, 2017, 2014, 2011, 2005, 2001, 1994, 1982, 1964, 1952, 1926]:
    cal = anadas[y]["calificacion"]
    excl = ["muy buena"] if cal == "Buena" else []  # "Buena" no debe darse por buena si responde "Muy buena"
    add(random.choice([f"¿Cómo calificó el Consejo Regulador la añada {y}?", f"¿Fue buena la cosecha de {y} en Rioja?",
                       f"¿Qué calificación oficial tiene la añada {y} de Rioja?"]),
        f"{cal}.", [cal.lower()], [f"anada_{y}", f"memoria_{y}"], "divulgativa", "consumidor", y, excluidas=excl)
for y in [2019, 2022, 1989]:
    v = anadas[y]["volumenes"]["vino_calificado_mill_litros"]
    vs = f"{v:.2f}".replace(".", ",")
    add(f"¿Cuántos millones de litros de vino se calificaron en la cosecha {y}?", f"{vs} millones de litros.", [alt(vs)],
        [f"anada_{y}"], "divulgativa", "consumidor", y)
add("¿Qué añadas de los últimos diez años (2016-2025) fueron calificadas como excelentes?",
    "2019 y 2025.", ["2019", "2025"], ["anada_2019", "anada_2025"], "divulgativa", "consumidor")

# 6) Sin respuesta en el corpus: miden si el sistema se abstiene en vez de inventar
sin_respuesta = [
    ("¿Qué precio medio se pagó por el kilo de uva tempranillo en la vendimia de 2026?", "profesional", 2026),
    ("¿Qué calificación tiene la añada 2026?", "consumidor", 2026),
    ("¿Cuál será el rendimiento máximo amparable de uva tinta en la campaña 2027?", "profesional", 2027),
    ("¿Cuántos turistas extranjeros visitaron Logroño en 2025?", "consumidor", 2025),
    ("¿Qué puntuación Parker obtuvo el Gran Reserva 2015 de Marqués de Murrieta?", "consumidor", 2015),
    ("¿Cuál es el rendimiento máximo amparable en la DO Ribera del Duero?", "profesional", None),
    ("¿Cuánto cuesta de media una botella de Rioja Reserva en los supermercados?", "consumidor", None),
    ("¿Cuántos empleados tiene la bodega CVNE?", "consumidor", None),
    ("¿Qué temperatura máxima se registró en Haro durante la vendimia de 2026?", "profesional", 2026),
    ("¿Cuántas hectáreas de viñedo tiene la región de Burdeos?", "consumidor", None),
    ("¿Qué subvenciones de la PAC puede pedir un viticultor riojano en 2027?", "profesional", 2027),
    ("¿Cuál es el mejor restaurante de Logroño para maridar un Rioja?", "consumidor", None),
    ("¿Cuántos litros de Rioja se exportaron a China en 2030?", "profesional", 2030),
    ("¿Quién es el enólogo de Bodegas Muga?", "consumidor", None),
    ("¿Qué rendimiento tiene la variedad Cabernet Sauvignon en Rioja?", "profesional", None),
    ("¿Cuál es el horario de visitas del Consejo Regulador los domingos?", "consumidor", None),
]
for preg, perfil, camp in sin_respuesta:
    add(preg, "No consta en la documentación oficial del corpus.", [], [], "sin_respuesta", perfil, camp, tiene=False)

with open(OUT, "w", encoding="utf-8") as f:
    for q in Q:
        f.write(json.dumps(q, ensure_ascii=False) + "\n")
from collections import Counter  # noqa: E402
print(f"{len(Q)} preguntas -> {OUT}")
print(Counter(q["tipo"] for q in Q), Counter(q["perfil"] for q in Q))
