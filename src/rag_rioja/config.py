"""Carga de configuración (settings.yaml) e inventario de fuentes (sources.yaml)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

# Raíz del proyecto: .../rag-doca-rioja (src/rag_rioja/config.py -> subir dos niveles)
ROOT = Path(__file__).resolve().parents[2]


def project_path(rel: str | Path) -> Path:
    """Convierte una ruta relativa del proyecto en absoluta."""
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


@lru_cache(maxsize=1)  # se lee una vez por ejecución: todos los módulos comparten la misma configuración
def load_settings(path: str | Path = "config/settings.yaml") -> dict:
    with open(project_path(path), encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_sources() -> list[dict]:
    """Devuelve la lista de fuentes declaradas en sources.yaml."""
    settings = load_settings()
    with open(project_path(settings["paths"]["sources"]), encoding="utf-8") as f:
        return yaml.safe_load(f)["fuentes"]


def get_path(key: str) -> Path:
    """Ruta absoluta de una entrada de settings.paths, creando la carpeta si no existe."""
    p = project_path(load_settings()["paths"][key])
    if p.suffix == "":
        p.mkdir(parents=True, exist_ok=True)
    return p


def load_env() -> None:
    """Carga variables de .env sin sobrescribir las del sistema."""
    try:
        from dotenv import load_dotenv

        # override=False: una variable ya definida en el sistema tiene prioridad sobre .env
        load_dotenv(project_path(".env"), override=False)
    except ImportError:
        pass


def get_api_key() -> str:
    load_env()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "Falta GEMINI_API_KEY. Copia .env.example a .env y añade tu clave."
        )
    return key
