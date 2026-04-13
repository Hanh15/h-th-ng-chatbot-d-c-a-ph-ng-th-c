"""
PHARMACEUTICAL AI ASSISTANT 2.0 - MEDICATION RECONCILIATION AGENT
Tổng hợp, chuẩn hóa và loại bỏ trùng lặp danh sách thuốc bệnh nhân đang dùng.
"""
import re
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel
from typing import List, Dict, Any
from backend.services.mapping_service import get_mapping_service
from backend.services.physical_id_service import get_physical_id_service

class ReconciliationAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.MEDICINE_RECONCILIATION,
            name="Chuyên gia Hòa giải Thuốc"
        )
        self.mapping_service = get_mapping_service()
        self.physical_service = get_physical_id_service()

    def reconcile(self, request: ChatRequest, collected_data: Dict[str, Any]) -> Dict[str, Any]:
        context = request.context or {}
        previous_profile = context.get("medication_profile", {})
        existing = previous_profile.get("medications", [])

        message = request.message or ""
        detected = list(collected_data.get("detected_drugs", []) or self.safety_engine.scan_text_for_drugs(message))

        # Bổ sung nhận diện vật lý (imprint/màu/hình) nếu có.
        physical = self.physical_service.identify(message)
        if physical and physical.get("name"):
            detected.append(physical["name"])

        seen = set()
        profile = []

        for item in existing:
            norm = str(item.get("normalized_name", "")).strip().lower()
            if norm and norm not in seen:
                seen.add(norm)
                profile.append(item)

        for raw in detected:
            if not raw:
                continue
            normalized = self.mapping_service.normalize_drug_name(raw)
            norm_key = str(normalized).strip().lower()
            if not norm_key:
                continue
            if norm_key in seen:
                continue
            seen.add(norm_key)
            profile.append(
                {
                    "raw_name": raw,
                    "normalized_name": normalized,
                }
            )

        missing_info = []
        if profile and not re.search(r"\b\d{2,4}\s*mg\b", message.lower()):
            missing_info.append("Thiếu hàm lượng (mg) của một hoặc nhiều thuốc đang dùng.")

        if not profile:
            missing_info.append("Chưa xác định được danh sách thuốc đang dùng.")

        return {
            "medications": profile,
            "missing_info": missing_info,
            "count": len(profile),
        }

    async def process(self, request: ChatRequest) -> ChatResponse:
        context = request.context or {}
        collected = context.get("collected_data", {})
        profile = self.reconcile(request, collected)

        if not profile["medications"]:
            return ChatResponse(
                message="Danh sách thuốc đang dùng trống.",
                agent_type=self.agent_type,
                confidence=1.0
            )

        summary_lines = []
        for med in profile["medications"]:
            generic = med["normalized_name"]
            original = med.get("raw_name", generic)
            line = f"- {generic.capitalize()}"
            if str(generic).lower() != str(original).lower():
                line += f" (Tên người dùng gọi: {original})"
            summary_lines.append(line)

        warnings = profile.get("missing_info", [])
        message = "Tôi đã tổng hợp danh sách thuốc đang dùng như sau:\n\n" + "\n".join(summary_lines)
        if warnings:
            message += "\n\n" + "\n".join(warnings)

        return ChatResponse(
            message=message,
            agent_type=self.agent_type,
            severity=SeverityLevel.LEVEL_3_MODERATE if warnings else SeverityLevel.LEVEL_1_INFO,
            confidence=1.0,
            metadata={"medication_profile": profile},
            warnings=warnings
        )
