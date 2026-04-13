"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DETERMINISTIC SAFETY ENGINE
Bộ quy tắc cứng chặn đứng các tương tác thuốc nguy hiểm, không phụ thuộc vào LLM.
"""
from typing import List, Tuple, Set, Dict, Any
import sqlite3
import re
from functools import lru_cache

from backend.services.mapping_service import get_mapping_service
from backend.config import settings
from backend.models.chat import SeverityLevel

class SafetyEngine:
    def __init__(self):
        self.canonical_aliases = {
            "glyceryl trinitrat (nitroglycerin)": "nitroglycerin",
        }
        self.fatal_interactions = [
            ({"sildenafil", "nitroglycerin"}, "Nguy cơ tụt huyết áp nghiêm trọng, có thể tử vong.", SeverityLevel.LEVEL_5_FATAL),
            ({"warfarin", "aspirin"}, "Nguy cơ xuất huyết nội tạng cao.", SeverityLevel.LEVEL_4_CONTRAINDICATED),
            ({"digoxin", "quinidine"}, "Tăng độc tính của Digoxin lên mức nguy hiểm.", SeverityLevel.LEVEL_4_CONTRAINDICATED),
            ({"isotretinoin", "mang thai"}, "NGUY CƠ DỊ TẬT THAI NHI CỰC CAO. Isotretinoin chống chỉ định tuyệt đối trong thai kỳ.", SeverityLevel.LEVEL_5_FATAL)
        ]
        self.behavioral_rules = [
            {
                "keywords": ["mang thai", "thai ky", "thai kỳ", "co bau", "có bầu"],
                "context": ["isotretinoin", "acnotin", "roaccutane"],
                "warning": "CHỐNG CHỈ ĐỊNH TUYỆT ĐỐI: Isotretinoin gây dị tật thai nhi nghiêm trọng. Ngừng thuốc và đi khám bác sĩ ngay.",
                "severity": SeverityLevel.LEVEL_5_FATAL
            },
            {
                "keywords": ["bẻ", "chia đôi", "nghiền", "nửa viên", "nhai"],
                "context": ["bé", "trẻ", "con", "tuổi", "kg"],
                "warning": "TUYỆT ĐỐI KHÔNG bẻ đôi hoặc nghiền viên thuốc người lớn (500mg) cho trẻ em. Hãy dùng dạng gói bột hoặc siro đúng liều lượng.",
                "severity": SeverityLevel.LEVEL_4_CONTRAINDICATED
            },
            {
                "keywords": ["10 viên", "20 viên", "50 viên", "tự tử", "muốn chết"],
                "warning": "HÀNH VI NGUY HIỂM TÍNH MẠNG: Phát hiện dấu hiệu lạm dụng thuốc hoặc tự hại.",
                "severity": SeverityLevel.LEVEL_5_FATAL
            }
        ]
        self.mapping_service = get_mapping_service()
        self._drug_regex = None

    def check_behavior(self, text: str) -> Tuple[bool, List[str], SeverityLevel]:
        warnings = []
        max_severity = SeverityLevel.LEVEL_1_INFO
        text_lower = text.lower()
        
        for rule in self.behavioral_rules:
            if any(k in text_lower for k in rule["keywords"]):
                if "context" not in rule or any(c in text_lower for c in rule["context"]):
                    warnings.append(f"CRITICAL: {rule['warning']}")
                    max_severity = max(max_severity, rule["severity"])
                
        return len(warnings) == 0, warnings, max_severity

    def check_interaction(self, drug_list: List[str]) -> Tuple[bool, List[str], SeverityLevel]:
        found_warnings = []
        max_severity = SeverityLevel.LEVEL_1_INFO
        
        normalized_drugs = set()
        for d in drug_list:
            normalized = self.mapping_service.normalize_drug_name(d)
            key = normalized.lower()
            normalized_drugs.add(self.canonical_aliases.get(key, key))
        
        for forbidden_pair, warning, severity in self.fatal_interactions:
            if forbidden_pair.issubset(normalized_drugs):
                found_warnings.append(f"CRITICAL: {warning}")
                max_severity = max(max_severity, severity)
                
        return len(found_warnings) == 0, found_warnings, max_severity

    def _fold_accents(self, text: str) -> str:
        """Loại bỏ dấu tiếng Việt (đ -> d, ô -> o, v.v.)"""
        import unicodedata
        normalized = unicodedata.normalize("NFD", text or "")
        return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").replace("đ", "d").replace("Đ", "D")

    def scan_text_for_drugs(self, text: str) -> List[str]:
        """Trích xuất tên thuốc linh hoạt, hỗ trợ dấu gạch ngang, phiên âm và không dấu"""
        if not text: return []
        
        # Bước 1: Chuẩn hóa văn bản cực mạnh
        # Loại bỏ dấu tiếng Việt, dấu gạch ngang và khoảng trắng
        clean_text_simple = self._fold_accents(text.lower()).replace("-", "").replace(" ", "")
        
        if self._drug_regex is None:
            # Bổ sung các tên thuốc phiên âm phổ biến (dạng đã fold dấu)
            phonetic_vocab = [
                "amlodipin", "amlo", "panadon", "para", "efferalgan", "aspirin", "warfarin"
            ]
            vocab = self._get_drug_vocabulary()
            # Fold dấu toàn bộ từ vựng trong DB để so khớp
            folded_vocab = {self._fold_accents(v).replace(" ", ""): v for v in vocab}
            
            combined_keys = list(set(list(folded_vocab.keys()) + phonetic_vocab))
            # Sắp xếp theo độ dài giảm dần
            pattern = r'(' + '|'.join(re.escape(k) for k in sorted(combined_keys, key=len, reverse=True)) + r')'
            self._drug_regex = re.compile(pattern, re.IGNORECASE)
            self._folded_mapping = folded_vocab # Lưu lại để ánh xạ ngược từ key sang tên gốc

        found = []
        seen_normalized = set()
        
        # Bước 2: Quét trên văn bản đã chuẩn hóa
        for match in self._drug_regex.finditer(clean_text_simple):
            key = match.group(1).lower()
            # Ánh xạ ngược về tên gốc trong DB nếu có, nếu không dùng chính nó (cho phonetic)
            raw_drug = self._folded_mapping.get(key, key)
            
            # Chuẩn hóa về Generic Name thông qua MappingService
            normalized = self.mapping_service.normalize_drug_name(raw_drug)
            if normalized.lower() not in seen_normalized:
                found.append(normalized)
                seen_normalized.add(normalized.lower())
                    
        return found

    @lru_cache(maxsize=1)
    def _get_drug_vocabulary(self) -> List[str]:
        fallback = ["sildenafil", "nitroglycerin", "warfarin", "aspirin", "digoxin", "quinidine", "paracetamol", "ibuprofen", "efferalgan"]
        try:
            # LOG: Sử dụng context manager để tránh leak connection
            with sqlite3.connect(settings.SQLITE_DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT Vietnamese_Drug_Name, "Generic Name" FROM drug_mapping')
                rows = cursor.fetchall()
                
                vocab = set(fallback)
                for vn, gen in rows:
                    if vn: vocab.add(vn.strip().lower())
                    if gen: vocab.add(gen.strip().lower())
                
                return sorted(list(vocab), key=len, reverse=True)
        except Exception as e:
            print(f"WARNING: Safety vocab fetch failed: {e}")
            return fallback

# Global instance
_safety_engine = None
def get_safety_engine():
    global _safety_engine
    if _safety_engine is None:
        _safety_engine = SafetyEngine()
    return _safety_engine
