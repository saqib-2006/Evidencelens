import os


OLLAMA_BASE_URL = os.getenv("EVIDENCELENS_OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_GENERATE_URL = f"{OLLAMA_BASE_URL}/api/generate"
OLLAMA_MODEL = os.getenv("EVIDENCELENS_OLLAMA_MODEL", "qwen3:4b")
