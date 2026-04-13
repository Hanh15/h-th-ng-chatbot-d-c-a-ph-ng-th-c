"""
PHARMACEUTICAL AI ASSISTANT 2.0 - REDACTION SERVICE
Ẩn danh hóa dữ liệu y tế (PII) trước khi lưu trữ hoặc huấn luyện.
"""
import re
import hashlib

class RedactionService:
    def __init__(self):
        # Các mẫu PII phổ biến
        self.patterns = {
            # Fix: Character class không dùng | bên trong []
            "phone": r"\b(0|84|\+84)[35789][0-9]{8}\b",
            "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            "id_card": r"\b[0-9]{9,12}\b",
            "name_prefix": r"(?i)(anh|chị|ông|bà|bé|cháu|bệnh nhân)\s+([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯ][a-zàáâãèéêìíòóôõùúăđĩũơư]+\s*){1,3}"
        }

    def redact(self, text: str) -> str:
        """Xóa bỏ các thông tin định danh cá nhân"""
        if not text:
            return text
            
        redacted = text
        # 1. Redact Phone, Email, ID
        redacted = re.sub(self.patterns["phone"], "[PHONE]", redacted)
        redacted = re.sub(self.patterns["email"], "[EMAIL]", redacted)
        redacted = re.sub(self.patterns["id_card"], "[ID]", redacted)
        
        # 2. Redact Tên riêng (Dựa trên prefix y tế)
        redacted = re.sub(self.patterns["name_prefix"], r"\1 [NAME]", redacted)
        
        return redacted

    def pseudonymize_id(self, original_id: str) -> str:
        """Tạo mã định danh giả (Hash) để không truy vết được người dùng thật"""
        return hashlib.sha256(original_id.encode()).hexdigest()[:12]

_redactor = None
def get_redactor():
    global _redactor
    if _redactor is None:
        _redactor = RedactionService()
    return _redactor
