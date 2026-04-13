"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DRUG MAPPING SERVICE
Chuẩn hóa tên thuốc từ tên thương mại sang hoạt chất gốc (Generic name).
"""
import sqlite3
import re
from backend.config import settings
from typing import Optional, List
from backend.rag.vector_store import VectorStoreProvider

class MappingService:
    def __init__(self):
        self.db_path = settings.SQLITE_DB_PATH
        # Khởi tạo VectorStore chuyên biệt cho mapping
        self.vector_mapping = VectorStoreProvider(collection_name="drug_names_semantic")

    def normalize_drug_name(self, drug_name: str) -> str:
        """Chuyển đổi tên bất kỳ về Generic Name chuẩn bằng SQLite + Semantic Vector"""
        if not drug_name:
            return drug_name
        normalized = drug_name.strip().lower()
        if not normalized or len(normalized) < 2:
            return normalized

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 1. ƯU TIÊN KHỚP CHÍNH XÁC (EXACT MATCH) - SQLite
            exact_query = (
                'SELECT "Generic Name", Vietnamese_Drug_Name FROM drug_mapping '
                'WHERE lower(Vietnamese_Drug_Name) = ? OR lower("Generic Name") = ? '
                'LIMIT 1'
            )
            cursor.execute(exact_query, (normalized, normalized))
            result = cursor.fetchone()

            # 2. KHỚP THEO TỪ KHÓA THÔNG MINH - SQLite
            if not result:
                word_query = (
                    'SELECT "Generic Name", Vietnamese_Drug_Name FROM drug_mapping '
                    'WHERE Vietnamese_Drug_Name LIKE ? OR "Generic Name" LIKE ? '
                    'ORDER BY '
                    '  CASE WHEN lower(Vietnamese_Drug_Name) = ? THEN 0 '
                    '       WHEN lower(Vietnamese_Drug_Name) LIKE ? THEN 1 '
                    '       ELSE 2 END, '
                    '  length(Vietnamese_Drug_Name) ASC '
                )
                cursor.execute(word_query, (f"%{normalized}%", f"%{normalized}%", normalized, f"{normalized}%"))
                all_results = cursor.fetchall()
                
                if all_results:
                    for res_generic, res_vn in all_results:
                        if normalized in res_generic.lower() or res_generic.lower() in normalized:
                            result = (res_generic,)
                            break
                    if not result:
                        result = (all_results[0][0],)

            conn.close()

            if result:
                print(f"LOG: SQLite Mapped '{drug_name}' to '{result[0]}'")
                return result[0]
            
            # 3. FALLBACK: SEMANTIC MAPPING (ChromaDB)
            # Dành cho trường hợp gõ sai chính tả hoặc gõ không dấu
            print(f"LOG: SQLite failed, trying semantic mapping for '{drug_name}'...")
            semantic_results = self.vector_mapping.search(normalized, top_k=1)
            
            if semantic_results and semantic_results[0]["similarity"] > 0.75:
                res = semantic_results[0]
                mapped_generic = res["metadata"]["generic_name"]
                print(f"LOG: Semantic Mapped '{drug_name}' to '{mapped_generic}' (Sim: {res['similarity']})")
                return mapped_generic

        except Exception as e:
            print(f"WARNING: Mapping failed: {e}")

        return normalized

    def get_common_strengths(self, drug_name: str) -> List[str]:
        """Lấy các hàm lượng phổ biến của thuốc từ DB"""
        if not drug_name:
            return []
        
        # Trích xuất tên gốc (ví dụ: "paracetamol (acetaminophen)" -> "paracetamol")
        core_name = drug_name.split('(')[0].strip().lower()
        strengths = set()
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Tìm kiếm các tên thuốc chứa từ khóa gốc và có chữ 'mg'
            query = (
                'SELECT Vietnamese_Drug_Name FROM drug_mapping '
                'WHERE lower(Vietnamese_Drug_Name) LIKE ? AND lower(Vietnamese_Drug_Name) LIKE "%mg%"'
            )
            cursor.execute(query, (f"%{core_name}%",))
            results = cursor.fetchall()
            
            for row in results:
                name = row[0].lower()
                # Trích xuất số đứng trước mg
                matches = re.findall(r"(\d+(?:[\.,]\d+)?)\s*mg", name)
                for m in matches:
                    # Chuẩn hóa về dạng số nguyên nếu là .0
                    val = m.replace(',', '.')
                    if val.endswith('.0'): val = val[:-2]
                    strengths.add(f"{val}mg")
            
            conn.close()
        except Exception as e:
            print(f"WARNING: Failed to get strengths: {e}")
            
        if not strengths:
            return []

        # Sắp xếp và giới hạn kết quả
        try:
            sorted_strengths = sorted(list(strengths), key=lambda x: float(x.replace("mg", "")), reverse=False)
            return sorted_strengths[:5]
        except:
            return sorted(list(strengths))[:5]


# Global instance
_mapping_service = None
def get_mapping_service():
    global _mapping_service
    if _mapping_service is None:
        _mapping_service = MappingService()
    return _mapping_service
