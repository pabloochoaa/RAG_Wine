"""Descarga reproducible de los PDF declarados en config/sources.yaml.

Solo descarga los que faltan en data/raw, con una pausa entre peticiones para no
saturar el servidor del Consejo Regulador.
"""

from __future__ import annotations

import time

import requests

from ..config import load_sources, project_path

# User-Agent identificado: algunos servidores rechazan el de requests y así el uso queda declarado
HEADERS = {"User-Agent": "Mozilla/5.0 (TFM UNIR - RAG DOCa Rioja; uso academico)"}


def download_all(pause_s: float = 2.0, overwrite: bool = False) -> dict:
    ok, skipped, failed = [], [], []
    for src in load_sources():
        dest = project_path(src["path"])
        if dest.exists() and not overwrite:
            skipped.append(src["id"])
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            r = requests.get(src["url"], headers=HEADERS, timeout=120)
            r.raise_for_status()
            if not r.content.startswith(b"%PDF"):  # una URL rota suele devolver una página HTML con código 200
                raise ValueError("la respuesta no es un PDF")
            dest.write_bytes(r.content)
            ok.append(src["id"])
            print(f"[OK] {src['id']} ({len(r.content) / 1e6:.1f} MB)")
        except Exception as e:  # noqa: BLE001
            failed.append((src["id"], str(e)))
            print(f"[ERROR] {src['id']}: {e}")
        time.sleep(pause_s)
    return {"descargados": ok, "ya_existian": skipped, "fallidos": failed}
