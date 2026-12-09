import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = (
    os.getenv("GROQ_API_KEY", "").strip()
    or os.getenv("AI_API_KEY", "").strip()
)

MODELS: dict[str, str] = {
    "GPT-OSS 120B (Best)": "openai/gpt-oss-120b",
    "GPT-OSS 20B (Fastest)": "openai/gpt-oss-20b",
    "Qwen3.6 27B (Code)": "qwen/qwen3.6-27b",
}

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_TOKENS = 2048
MAX_CONTEXT_ROWS = 250
