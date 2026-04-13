"""
PHARMACEUTICAL AI ASSISTANT 2.0 - RETRIEVER
Cầu nối truy xuất dữ liệu từ Vector Store cho các Agent.
"""
import sqlite3
from typing import List, Dict, Any, Optional
from backend.config import settings
from backend.rag.vector_store import get_vector_store
from backend.rag.graph_store import get_graph_store

class Retriever:
    def __init__(self):
        self.vs = get_vector_store()
        self.gs = get_graph_store()
        self.threshold = settings.SIMILARITY_THRESHOLD

    def retrieve(self, query: str, top_k: int = 5, section: Optional[str] = None) -> List[Dict[str, Any]]:
        """Truy xuất thông tin với cơ chế lọc section nếu cần (Vector Search)"""
        filter_dict = None
        if section:
            filter_dict = {"section": section}
            
        results = self.vs.search(query, top_k=top_k, filter_dict=filter_dict)
        
        # Lọc theo ngưỡng tương đồng
        filtered = [res for res in results if res['similarity'] >= self.threshold]
        
        # Log để debug (Zero Emoji Policy)
        if not filtered and results:
            print(f"LOG: Top result similarity ({results[0]['similarity']}) below threshold ({self.threshold})")
            
        return filtered

    def retrieve_hybrid(self, drug_name: str, query: str, top_k: int = 5, section: Optional[str] = None) -> Dict[str, Any]:
        """Truy xuất Hybrid (Vector Search + Graph Search)"""
        # Vector Search
        vector_results = self.retrieve(query, top_k, section)
        
        # Graph Search
        graph_interactions = self.gs.get_drug_interactions(drug_name)
        graph_indications = self.gs.get_drug_indications(drug_name)
        
        return {
            "vector_results": vector_results,
            "graph_data": {
                "interactions": graph_interactions,
                "indications": graph_indications
            }
        }

    def format_context(self, results: List[Dict[str, Any]]) -> str:
        """Chuyển đổi kết quả truy xuất (Vector) thành văn bản ngữ cảnh cho LLM"""
        if not results:
            return ""
            
        context_parts = []
        for i, res in enumerate(results):
            meta = res['metadata']
            source_info = f"[Nguồn {i+1}: {meta.get('title', 'Dược điển VN')} - Mục: {meta.get('section', 'Chung')}]"
            context_parts.append(f"{source_info}\n{res['content']}")
            
        return "\n\n---\n\n".join(context_parts)

    def format_hybrid_context(self, hybrid_results: Dict[str, Any]) -> str:
        """Chuyển đổi kết quả Hybrid thành văn bản ngữ cảnh cho LLM"""
        context = ""
        
        # Graph Data Context
        graph_data = hybrid_results.get("graph_data", {})
        interactions = graph_data.get("interactions", [])
        indications = graph_data.get("indications", [])
        
        if interactions or indications:
            context += "[CƠ SỞ DỮ LIỆU ĐỒ THỊ (XÁC THỰC CAO)]\n"
            if indications:
                context += f"- Chỉ định y khoa: {', '.join(indications)}\n"
            if interactions:
                context += "- Tương tác thuốc phát hiện:\n"
                for interaction in interactions:
                    context += f"  * Với {interaction['target_drug']}: {interaction['interaction_desc']} (Mức độ: {interaction['severity']})\n"
            context += "\n"
            
        # Vector Data Context
        vector_results = hybrid_results.get("vector_results", [])
        if vector_results:
            # Kiểm tra độ tin cậy trung bình
            avg_sim = sum(res['similarity'] for res in vector_results) / len(vector_results)
            if avg_sim < 0.45:
                context += "!!! CẢNH BÁO: DỮ LIỆU TRÍCH XUẤT CÓ ĐỘ TIN CẬY THẤP. HÃY CẨN TRỌNG !!!\n"
            
            context += "[DỮ LIỆU VĂN BẢN (DƯỢC ĐIỂN)]\n"
            context += self.format_context(vector_results)
        
        return context

    def extract_sources(self, results: List[Dict[str, Any]]) -> List[str]:
        """Lấy danh sách các URL nguồn để hiển thị cho người dùng"""
        sources = []
        for res in results:
            url = res['metadata'].get('url')
            if url and url not in sources:
                sources.append(url)
        return sources

# Global instance
_retriever = None
def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever
