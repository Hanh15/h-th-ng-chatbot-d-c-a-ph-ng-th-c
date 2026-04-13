"""
PHARMACEUTICAL AI ASSISTANT 2.0 - VECTOR STORE CORE
Quản lý ChromaDB với cấu hình Cosine Similarity và Embedding chuẩn hóa.
"""
import chromadb
from chromadb.config import Settings as ChromaSettings
from pathlib import Path
import uuid
from typing import List, Dict, Any, Optional
from backend.config import settings
from backend.rag.embeddings import get_embedding_service

class VectorStoreProvider:
    def __init__(self, collection_name: str = None):
        self.collection_name = collection_name or settings.VECTOR_COLLECTION_NAME
        self.embedding_service = get_embedding_service()

        # Khởi tạo Client với fallback để tránh crash khi Chroma backend lỗi trạng thái.
        self.client = self._create_client_with_fallback()
        
        # BÀI HỌC: Ép buộc cosine space để điểm similarity chính xác
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "hnsw:space": "cosine",
                "description": "Dữ liệu Dược điển Việt Nam chuẩn hóa v2"
            }
        )
        print(f"LOG: VectorStore initialized collection '{self.collection_name}' using COSINE space")

    def _create_client_with_fallback(self):
        persist_dir = settings.CHROMA_PERSIST_DIR

        try:
            return chromadb.PersistentClient(path=persist_dir)
        except Exception as e:
            print(f"WARNING: PersistentClient init failed: {e}")

        try:
            chroma_settings = ChromaSettings(
                is_persistent=True,
                persist_directory=persist_dir,
                chroma_api_impl="chromadb.api.segment.SegmentAPI",
            )
            print("WARNING: Falling back to SegmentAPI persistent mode")
            return chromadb.Client(chroma_settings)
        except Exception as e:
            print(f"WARNING: SegmentAPI persistent mode failed: {e}")

        print("WARNING: Falling back to in-memory Chroma client (data not persisted)")
        return chromadb.Client()

    async def add_documents(self, texts: List[str], metadatas: List[Dict[str, Any]], ids: Optional[List[str]] = None):
        """Thêm tài liệu vào kho vector theo lô"""
        if not texts:
            return
        
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in texts]
            
        # Tính toán embedding bằng service chuẩn
        embeddings = self.embedding_service.embed_texts(texts)
        
        # Lưu vào ChromaDB
        self.collection.add(
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )
        print(f"LOG: Added {len(texts)} documents to VectorStore")

    def search(self, query: str, top_k: int = None, filter_dict: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Tìm kiếm tương đồng"""
        k = top_k or settings.TOP_K
        query_vector = self.embedding_service.embed_query(query)
        
        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=k,
            where=filter_dict
        )
        
        formatted_results = []
        if results['ids'] and results['ids'][0]:
            for i in range(len(results['ids'][0])):
                distance = results['distances'][0][i]
                # Cosine distance = 1 - cosine_similarity -> similarity = 1 - distance
                similarity = 1.0 - distance
                
                formatted_results.append({
                    "content": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "similarity": round(similarity, 4),
                    "id": results['ids'][0][i]
                })
        
        return formatted_results

    def delete_collection(self):
        """Xóa toàn bộ dữ liệu trong collection hiện tại"""
        self.client.delete_collection(self.collection_name)
        print(f"WARNING: Deleted collection {self.collection_name}")

# Global instance provider
_vector_store = None
def get_vector_store() -> VectorStoreProvider:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreProvider()
    return _vector_store
