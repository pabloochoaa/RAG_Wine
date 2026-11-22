"""Cliente mínimo de Gemini (google-genai). La clave se lee de .env (GEMINI_API_KEY)."""

from __future__ import annotations

from ..config import get_api_key, load_settings


class GeminiClient:
    def __init__(self, model: str | None = None):
        from google import genai

        cfg = load_settings()["generation"]
        self.client = genai.Client(api_key=get_api_key())
        self.model = model or cfg["model"]
        self.temperature = cfg["temperature"]  # 0: respuestas deterministas y pegadas al contexto (reproducibles en la evaluación)
        self.max_tokens = cfg["max_output_tokens"]

    def generate(self, system: str, user: str) -> str:
        from google.genai.types import GenerateContentConfig

        r = self.client.models.generate_content(
            model=self.model,
            contents=user,
            config=GenerateContentConfig(system_instruction=system, temperature=self.temperature,
                                         max_output_tokens=self.max_tokens),
        )
        return (r.text or "").strip()
