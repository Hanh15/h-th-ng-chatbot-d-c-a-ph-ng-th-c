"""
PHARMACEUTICAL AI ASSISTANT 2.0 - UNIFIED EMBEDDINGS
Đảm bảo tính nhất quán 100% giữa Ingestion và Retrieval.
"""
from typing import List
from sentence_transformers import SentenceTransformer
from backend.config import settings

class EmbeddingService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            instance = super(EmbeddingService, cls).__new__(cls)
            # Khởi tạo mô hình một lần duy nhất (Singleton)
            print(f"LOG: Loading Embedding Model: {settings.EMBEDDING_MODEL}")
            instance.model = SentenceTransformer(
                settings.EMBEDDING_MODEL,
                device=settings.EMBEDDING_DEVICE
            )
            cls._instance = instance
        elif not hasattr(cls._instance, "model"):
            # Fallback an toàn nếu instance tồn tại nhưng model chưa được gắn.
            print(f"LOG: Re-initializing Embedding Model: {settings.EMBEDDING_MODEL}")
            cls._instance.model = SentenceTransformer(
                settings.EMBEDDING_MODEL,
                device=settings.EMBEDDING_DEVICE
            )
        return cls._instance

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Chuyển đổi danh sách văn bản thành danh sách vector"""
        if not texts:
            return []
        # Chuyển đổi sang float list để lưu vào ChromaDB
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    def embed_query(self, text: str) -> List[float]:
        """Chuyển đổi một câu truy vấn thành vector"""
        return self.embed_texts([text])[0]

# Hàm tiện ích để lấy service
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
