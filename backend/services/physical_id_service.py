"""
PHARMACEUTICAL AI ASSISTANT 2.0 - PHYSICAL IDENTIFICATION SERVICE
Nhận diện thuốc dựa trên ký hiệu in (Imprint), màu sắc và hình dáng.
"""
from typing import Optional, Dict

class PhysicalIdentificationService:
    def __init__(self):
        # Bộ dữ liệu mẫu về ký hiệu và đặc điểm thuốc (Thực tế sẽ nạp từ DB lớn)
        self.imprint_db = {
            "pd 155": {"name": "Atorvastatin", "strength": "20mg", "type": "Mỡ máu"},
            "pd 156": {"name": "Atorvastatin", "strength": "40mg", "type": "Mỡ máu"},
            "lilly 3228": {"name": "Fluoxetine", "strength": "20mg", "type": "Trầm cảm"},
        }
        self.appearance_db = {
            "hồng xanh nấm": {"name": "Itraconazole", "type": "Trị nấm"},
            "vàng tròn số 5": {"name": "Diazepam", "strength": "5mg", "type": "Thuốc ngủ"},
        }

    def identify(self, text: str) -> Optional[Dict]:
        """Tìm kiếm tên thuốc dựa trên mô tả vật lý"""
        text_lower = text.lower()
        
        # 1. Check Imprint (Ưu tiên độ chính xác cao nhất)
        for imprint, data in self.imprint_db.items():
            if imprint in text_lower:
                return data
        
        # 2. Check Appearance (Màu sắc + Công dụng)
        for desc, data in self.appearance_db.items():
            # Nếu có màu sắc và từ khóa công dụng đồng thời
            keywords = desc.split()
            if all(k in text_lower for k in keywords):
                return data
                
        return None

_physical_id_service = None
def get_physical_id_service():
    global _physical_id_service
    if _physical_id_service is None:
        _physical_id_service = PhysicalIdentificationService()
    return _physical_id_service
