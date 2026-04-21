"""Configuration management - supporte OpenAI, Groq, et Ollama.

Pour switcher de provider, change juste LLM_PROVIDER dans .env:
  - LLM_PROVIDER=openai  -> utilise l'API OpenAI (cloud, payant, recommande)
  - LLM_PROVIDER=groq    -> utilise l'API Groq (cloud, rapide, gratuit)
  - LLM_PROVIDER=ollama  -> utilise Ollama local
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings"""

    # ===== LLM provider selection =====
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()

    # ===== OpenAI (cloud, payant, recommande pour la prod) =====
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # ===== Groq (cloud, gratuit, rapide) =====
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    # ===== Ollama (local, gratuit, fallback) =====
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

    # ===== Google Calendar =====
    GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary")
    GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
    GOOGLE_TOKEN_PATH = os.getenv("GOOGLE_TOKEN_PATH", "token.pickle")

    # ===== Speech =====
    STT_MODEL = os.getenv("STT_MODEL", "base")
    TTS_VOICE = os.getenv("TTS_VOICE", "fr-FR-DeniseNeural")

    # ===== Server =====
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "8000"))
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

    # ===== Logging =====
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # ===== Application =====
    APP_NAME = "Voice Appointment Agent"
    APP_VERSION = "1.0.0"

    # ===== Business hours =====
    BUSINESS_START_HOUR = 9
    BUSINESS_END_HOUR = 17
    APPOINTMENT_DURATION = 30

    @classmethod
    def get_llm_config(cls):
        """Retourne (base_url, api_key, model) selon le provider configure."""
        provider = cls.LLM_PROVIDER
        if provider == "openai":
            if not cls.OPENAI_API_KEY:
                raise RuntimeError(
                    "OPENAI_API_KEY manquant dans .env - "
                    "obtiens une cle sur https://platform.openai.com/api-keys"
                )
            return cls.OPENAI_BASE_URL, cls.OPENAI_API_KEY, cls.OPENAI_MODEL
        if provider == "groq":
            if not cls.GROQ_API_KEY:
                raise RuntimeError(
                    "GROQ_API_KEY manquant dans .env - "
                    "obtiens une cle gratuite sur https://console.groq.com/keys"
                )
            return cls.GROQ_BASE_URL, cls.GROQ_API_KEY, cls.GROQ_MODEL
        if provider == "ollama":
            return cls.OLLAMA_BASE_URL, "ollama", cls.OLLAMA_MODEL
        raise RuntimeError(
            f"LLM_PROVIDER={provider} non supporte. "
            "Utilise 'openai', 'groq' ou 'ollama'."
        )


settings = Settings()
