import os
import secrets
import base64
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
VECTOR_STORE_DIR = BASE_DIR / "vector_store"
DB_PATH = BASE_DIR / "support_agent.db"

if "APP_MASTER_KEY" not in os.environ:
    os.environ["APP_MASTER_KEY"] = secrets.token_hex(32)

class Config:
    DEFAULT_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
    DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    DEFAULT_OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "3"))
    RETRIEVAL_CONFIDENCE_THRESHOLD = float(os.getenv("RETRIEVAL_CONFIDENCE_THRESHOLD", "0.6"))
    
    CHUNK_SIZE = 500
    CHUNK_OVERLAP = 50
    
    FRUSTRATION_THRESHOLD = 0.7
    CONSECUTIVE_NEGATIVE_TURNS_THRESHOLD = 3
    SENSITIVE_KEYWORDS = [
        "refund", "billing", "lawyer", "legal", "cancel account", "sue", 
        "court", "attorney", "chargeback", "class action", "fraud", "unauthorized charge"
    ]
    
    @staticmethod
    def get_api_key(p: str) -> str:
        if p.lower() == "gemini":
            return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        elif p.lower() == "openai":
            return os.getenv("OPENAI_API_KEY") or ""
        return ""

    @staticmethod
    def obfuscate_key(k: str) -> str:
        if not k:
            return ""
        mk = os.environ["APP_MASTER_KEY"].encode()
        kb = k.encode()
        out = bytearray(len(kb))
        for i in range(len(kb)):
            out[i] = kb[i] ^ mk[i % len(mk)]
        return base64.b64encode(out).decode('utf-8')

    @staticmethod
    def deobfuscate_key(ok: str) -> str:
        if not ok:
            return ""
        try:
            mk = os.environ["APP_MASTER_KEY"].encode()
            ob = base64.b64decode(ok.encode('utf-8'))
            out = bytearray(len(ob))
            for i in range(len(ob)):
                out[i] = ob[i] ^ mk[i % len(mk)]
            return out.decode('utf-8')
        except Exception:
            return ""
