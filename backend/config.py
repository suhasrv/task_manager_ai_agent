from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    # API Configuration
    API_TITLE: str = "Task Manager Agent API"
    API_VERSION: str = "1.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    FRONTEND_URL: str = ""
    CORS_ORIGINS: str = "*"
    DEMO_CHAT_RATE_LIMIT_PER_HOUR: int = 20
    
    # NVIDIA NIM LLM Configuration (3-Tier Nemotron Architecture)
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    NVIDIA_SUPER_VL_MODEL: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    NVIDIA_SUPER_VL_API_KEY: str = ""
    NVIDIA_LIGHTNING_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_LIGHTNING_API_KEY: str = ""
    NVIDIA_ULTRA_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b"
    NVIDIA_ULTRA_API_KEY: str = ""
    LLM_MODEL: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    LLM_TEMPERATURE: float = 0.7
    LLM_PROVIDER: str = "nvidia"
    
    # Database Configuration
    SUPABASE_URL: str = ""
    SUPABASE_API_KEY: str = ""
    SUPABASE_DB_NAME: str = "task_manager"
    
    # ChromaDB Configuration
    CHROMADB_PERSIST_DIR: str = "./chroma_data"
    CHROMADB_COLLECTION_NAME: str = "task_embeddings"
    
    # External APIs
    GOOGLE_CALENDAR_API_KEY: str = ""
    NOTION_API_KEY: str = ""
    
    # Scheduler Configuration
    SCHEDULER_ENABLED: bool = True
    REMINDER_CHECK_INTERVAL_MINUTES: int = 5
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_MAX_ENTRIES: int = 30
    LOG_RETENTION_MINUTES: int = 30

    # Langfuse Observability (Opt-In by default to protect 50k/mo free tier)
    LANGFUSE_TRACING_ENABLED: bool = False
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_BASE_URL: str = "https://cloud.langfuse.com"

    # Frontend Configuration (optional, used by frontend)
    API_URL: str = "http://localhost:8000/api/v1"

    def get_cors_origins(self) -> List[str]:
        """Parse comma-separated CORS_ORIGINS plus FRONTEND_URL into explicit origin list."""
        raw = [o.strip().rstrip("/") for o in (self.CORS_ORIGINS or "").split(",") if o.strip()]
        if not raw or raw == ["*"]:
            if self.FRONTEND_URL.strip():
                origins = [
                    self.FRONTEND_URL.strip().rstrip("/"),
                    "http://localhost:8501",
                    "http://127.0.0.1:8501",
                ]
                return list(dict.fromkeys(origins))
            return ["*"]
        if self.FRONTEND_URL.strip():
            f_url = self.FRONTEND_URL.strip().rstrip("/")
            if f_url not in raw:
                raw.append(f_url)
        return raw

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True
    )

@lru_cache()
def get_settings() -> Settings:
    return Settings()