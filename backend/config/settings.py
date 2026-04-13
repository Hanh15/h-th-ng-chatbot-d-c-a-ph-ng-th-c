"""
PHARMACEUTICAL AI ASSISTANT 2.0 - CORE CONFIGURATION
Sử dụng Pydantic Settings v2 để quản lý cấu hình tập trung.
Đảm bảo load đúng tệp .env từ thư mục gốc của dự án.
"""
import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator

# Xác định đường dẫn gốc của project
ROOT_DIR = Path(__file__).parent.parent.parent
ENV_FILE = ROOT_DIR / ".env"

class Settings(BaseSettings):
    # --- ĐƯỜNG DẪN GỐC ---
    ROOT_DIR: Path = ROOT_DIR
    
    # --- THÔNG TIN ỨNG DỤNG ---
    APP_NAME: str = "PharmaAssistant-V2"
    DEBUG: bool = Field(default=False)
    
    # --- LLM & AI ---
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = Field(default="gpt-4o")
    OPENAI_TIMEOUT_SECONDS: int = Field(default=12)
    OPENAI_MAX_RETRIES: int = Field(default=1)
    ENABLE_RESPONSE_EVALUATION: bool = Field(default=False)
    
    # --- EMBEDDING ---
    EMBEDDING_MODEL: str = Field(default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    EMBEDDING_DEVICE: str = Field(default="cpu")
    
    # --- RAG & DATABASE ---
    CHROMA_PERSIST_DIR: str = str(ROOT_DIR / "data" / "embeddings" / "chroma")
    VECTOR_COLLECTION_NAME: str = "pharmaceutical_knowledge_v2"
    SIMILARITY_THRESHOLD: float = Field(default=0.25)
    TOP_K: int = Field(default=5)
    
    # --- NEO4J ---
    NEO4J_URI: str = Field(default="bolt://localhost:7687")
    NEO4J_USER: str = Field(default="neo4j")
    NEO4J_PASSWORD: str = Field(default="password")
    
    # --- SQLITE ---
    SQLITE_DB_PATH: str = str(ROOT_DIR / "data" / "master" / "drug_mapping.sqlite")

    # --- CELERY & REDIS ---
    REDIS_URL: str = Field(default="redis://localhost:6379/0")

    # --- SECURITY ---
    FRONTEND_URL: str = Field(default="http://localhost:3000")

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding='utf-8',
        extra='ignore',
        env_priority=1 # Ưu tiên giá trị trong file .env hơn biến môi trường hệ thống
    )

    def ensure_directories(self):
        """Tạo các thư mục cần thiết nếu chưa có"""
        paths = [
            ROOT_DIR / "data" / "embeddings",
            ROOT_DIR / "data" / "master",
            ROOT_DIR / "logs"
        ]
        for p in paths:
            p.mkdir(parents=True, exist_ok=True)

# Khởi tạo instance settings toàn cục
try:
    settings = Settings()
    settings.ensure_directories()
    # In thông báo để debug lúc khởi động (Zero Emoji Policy - dùng text prefix)
    print(f"LOG: Configuration loaded from {ENV_FILE}")
except Exception as e:
    print(f"CRITICAL: Failed to load configuration: {e}")
    raise e
