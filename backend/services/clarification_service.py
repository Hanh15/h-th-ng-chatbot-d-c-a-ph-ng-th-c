"""
PHARMACEUTICAL AI ASSISTANT 2.0 - CLARIFICATION SERVICE
Bắt buộc thu thập dữ liệu tối thiểu trước khi đưa ra khuyến nghị chuyên môn.
"""
from __future__ import annotations
import re
import unicodedata
from typing import Any, Dict, List, Optional
from backend.models.chat import ChatRequest
from backend.services.mapping_service import get_mapping_service
from backend.services.safety_engine import get_safety_engine
from backend.services.physical_id_service import get_physical_id_service

class ClarificationService:
    def __init__(self):
        self.mapping_service = get_mapping_service()
        self.safety_engine = get_safety_engine()
        self.physical_service = get_physical_id_service()

    def _extract_from_text(self, text: str, pending_field: Optional[str] = None) -> Dict[str, Any]:
        lower_text = text.lower().strip()
        folded_text = self._fold_text(lower_text)
        data: Dict[str, Any] = {}
        
        # LOG: Nhận diện tác nhân đời sống (Lifestyle/Food factors)
        lifestyle_map = {
            "ca phe": "cà phê", "coffee": "cà phê",
            "ruou": "rượu", "bia": "rượu", "alcohol": "rượu",
            "sua": "sữa", "milk": "sữa",
            "thuoc la": "thuốc lá", "smoking": "thuốc lá",
            "nuoc buoi": "nước bưởi", "grapefruit": "nước bưởi"
        }
        detected_lifestyle = []
        for l_key, l_val in lifestyle_map.items():
            if l_key in folded_text:
                detected_lifestyle.append(l_val)
        if detected_lifestyle:
            data["detected_lifestyle"] = detected_lifestyle

        # LOG: Tự động nhận diện đối tượng nhi khoa (Implicit Age)
        child_markers = ["bé", "be ", "con ", "trẻ", "tre em", "nhi khoa"]
        if any(m in lower_text for m in child_markers):
            data["is_pediatric_context"] = True

        # LOG: Xử lý con số đơn lẻ (Bare Numbers)
        if re.match(r"^\d+(?:[\.,]\d+)?$", lower_text):
            val = float(lower_text.replace(",", "."))
            if pending_field == "age_years":
                data["age_years"] = int(val)
            elif pending_field == "weight_kg":
                data["weight_kg"] = val
            elif pending_field == "medication_strength_mg":
                data["medication_strength_mg"] = int(val)

        # Trích xuất thông thường (có đơn vị)
        age_match = re.search(r"\b(\d{1,2})\s*(tuoi|tuổi|years?|yo)\b", lower_text)
        if age_match: data["age_years"] = int(age_match.group(1))

        weight_match = re.search(r"\b(\d{1,3}(?:[\.,]\d+)?)\s*kg\b", lower_text)
        if weight_match: data["weight_kg"] = float(weight_match.group(1).replace(",", "."))

        strength_match = re.search(r"\b(\d{2,4})\s*mg\b", lower_text)
        if strength_match: data["medication_strength_mg"] = int(strength_match.group(1))

        # Nhận diện triệu chứng
        symptoms_map = {"say xe": "say xe", "sốt": "sốt", "đau đầu": "đau đầu", "ho": "ho", "nôn": "nôn"}
        for s_key, s_val in symptoms_map.items():
            if s_key in folded_text:
                data.setdefault("detected_symptoms", []).append(s_val)

        # Nhận diện thuốc
        raw_detected_drugs = self.safety_engine.scan_text_for_drugs(lower_text)
        detected_drugs = []
        for d in raw_detected_drugs:
            normalized = self.mapping_service.normalize_drug_name(d)
            if normalized.lower() not in [idx.lower() for idx in detected_drugs]:
                detected_drugs.append(normalized)
        
        if detected_drugs:
            data["detected_drugs"] = detected_drugs
            data["medication_name"] = detected_drugs[0]
        elif data.get("detected_symptoms"):
            data["medication_name"] = None

        return data

    def check_request(self, intent: str, request: ChatRequest) -> Dict[str, Any]:
        """Phiên bản đồng bộ để tương thích với các Agent cũ"""
        context = request.context or {}
        clarification_ctx = context.get("clarification_context", {})
        base_data = context.get("collected_data", {}) or clarification_ctx.get("collected_data", {})

        extracted = self._extract_from_text(request.message)
        collected = {**base_data, **extracted}
        
        if intent == "dosage_advisor":
            return self._check_dosage(request.message, collected)
        if intent == "interaction_checker":
            return self._check_interaction(request.message, collected)
        
        return {"requires_clarification": False, "collected_data": collected, "enriched_message": request.message, "metadata": {"requires_clarification": False, "collected_data": collected}}

    async def check_request_async(self, intent: str, request: ChatRequest) -> Dict[str, Any]:
        context = request.context or {}
        clarification_ctx = context.get("clarification_context", {})
        base_data = context.get("collected_data", {}) or clarification_ctx.get("collected_data", {})
        
        pending_field = None
        if clarification_ctx.get("mode") == "missing_fields" and clarification_ctx.get("follow_up_questions"):
            q = clarification_ctx["follow_up_questions"][0].lower()
            if "tuổi" in q: pending_field = "age_years"
            elif "cân nặng" in q: pending_field = "weight_kg"
            elif "hàm lượng" in q: pending_field = "medication_strength_mg"

        extracted = self._extract_from_text(request.message, pending_field)
        
        if not extracted.get("medication_name") and not extracted.get("detected_symptoms"):
            llm_drugs = await self.extract_drugs_with_llm(request.message)
            if llm_drugs:
                extracted["detected_drugs"] = llm_drugs
                extracted["medication_name"] = llm_drugs[0]

        collected = {**base_data, **extracted}
        
        if intent == "dosage_advisor":
            return self._check_dosage(request.message, collected, is_follow_up=bool(pending_field))
        if intent == "interaction_checker":
            return self._check_interaction(request.message, collected)
        
        return {"requires_clarification": False, "collected_data": collected, "enriched_message": request.message, "metadata": {"requires_clarification": False, "collected_data": collected}}

    def _check_dosage(self, original_message: str, collected: Dict[str, Any], is_follow_up: bool = False) -> Dict[str, Any]:
        if not collected.get("medication_name") and collected.get("detected_symptoms"):
            symptom = collected['detected_symptoms'][0]
            return {
                "requires_clarification": False,
                "collected_data": collected,
                "metadata": {
                    "requires_clarification": False,
                    "is_recommendation_request": True,
                    "clarification_context": {"pending_intent": "dosage_advisor", "mode": "recommend_drug", "options": ["Paracetamol", "Ibuprofen"] if symptom=="sốt" else [], "collected_data": collected}
                }
            }

        required_core = ["age_years", "weight_kg", "medication_name"]
        missing_core = [f for f in required_core if f not in collected]

        dosage_calculation_markers = ["bao nhiêu", "bao nhieu", "mấy viên", "may vien", "liều", "lieu", "uống như thế nào"]
        needs_strict_numbers = is_follow_up or any(m in original_message.lower() for m in dosage_calculation_markers)

        if missing_core and needs_strict_numbers:
            next_field = missing_core[0]
            labels = {
                "age_years": "Bạn cho tôi biết tuổi người dùng thuốc?",
                "weight_kg": "Bạn cho tôi biết cân nặng gần đúng (kg)?",
                "medication_name": "Bạn cho tôi biết tên thuốc cụ thể?",
            }
            question = labels[next_field]
            return {
                "requires_clarification": True,
                "collected_data": collected,
                "message": f"Tôi cần thêm thông tin để tư vấn liều an toàn: {question}",
                "metadata": {"requires_clarification": True, "collected_data": collected, "clarification_context": {"pending_intent": "dosage_advisor", "mode": "missing_fields", "follow_up_questions": [question], "collected_data": collected}}
            }

        return {"requires_clarification": False, "collected_data": collected, "enriched_message": original_message, "metadata": {"requires_clarification": False, "collected_data": collected}}

    async def extract_drugs_with_llm(self, text: str) -> List[str]:
        system_prompt = "Bóc tách tên thuốc/hoạt chất. Trả về danh sách ngăn cách dấu phẩy hoặc 'null'. Ví dụ: Puritan's Pride Zinc -> Zinc."
        try:
            from backend.agents.general_agent import GeneralAgent
            res = await GeneralAgent().get_llm_response(system_prompt, text)
            return [] if "null" in res.lower() else [d.strip() for d in res.split(",")]
        except: return []

    def _fold_text(self, text: str) -> str:
        normalized = unicodedata.normalize("NFD", text)
        return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").lower()

    def _extract_colloquial_drug_aliases(self, folded_text: str) -> List[str]:
        alias_map = {"amlodipin": "amlodipine", "panadol": "paracetamol", "zinc": "kẽm", "kem": "kẽm"}
        found = []
        for alias, canonical in alias_map.items():
            if alias in folded_text: found.append(canonical)
        return found

    def _check_interaction(self, original_message: str, collected: Dict[str, Any]) -> Dict[str, Any]:
        drugs = collected.get("detected_drugs", [])
        lifestyle = collected.get("detected_lifestyle", [])
        risk_keywords = ["hại", "ảnh hưởng", "tác dụng phụ", "nguy hiểm", "được không", "uống cùng"]
        
        is_query = any(k in original_message.lower() for k in risk_keywords)
        
        if len(drugs) >= 2 or (len(drugs) >= 1 and (lifestyle or is_query)):
            return {"requires_clarification": False, "collected_data": collected, "metadata": {"requires_clarification": False, "collected_data": collected}}
            
        question = "Bạn cho tôi tên thêm 1 thuốc nữa để kiểm tra tương tác cho chính xác."
        return {
            "requires_clarification": True,
            "collected_data": collected,
            "message": "Tôi cần tên của ít nhất 2 loại thuốc để so khớp tương tác.",
            "metadata": {"requires_clarification": True, "collected_data": collected, "clarification_context": {"pending_intent": "interaction_checker", "mode": "missing_drugs", "follow_up_questions": [question], "collected_data": collected}}
        }

_clarification_service = None
def get_clarification_service():
    global _clarification_service
    if _clarification_service is None:
        _clarification_service = ClarificationService()
    return _clarification_service
