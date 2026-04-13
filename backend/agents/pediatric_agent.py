"""
PHARMACEUTICAL AI ASSISTANT 2.0 - PEDIATRIC SAFETY AGENT
Chuyên gia kiểm soát an toàn cho đối tượng nhi khoa.
"""
import re
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel

class PediatricSafetyAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.PEDIATRIC_SAFETY,
            name="Chuyên gia An toàn Nhi khoa"
        )

    def assess(self, request: ChatRequest, collected: dict, medication_profile: dict | None = None) -> dict:
        text = (request.message or "").lower()
        medication_profile = medication_profile or {}
        meds = medication_profile.get("medications", [])

        age = collected.get("age_years")
        if age is None:
            m = re.search(r"\b(\d{1,2})\s*(tuoi|tuổi|yo|years?)\b", text)
            if m:
                age = int(m.group(1))

        weight = collected.get("weight_kg")
        if weight is None:
            m = re.search(r"\b(\d{1,3}(?:[\.,]\d+)?)\s*kg\b", text)
            if m:
                weight = float(m.group(1).replace(",", "."))

        strength = collected.get("medication_strength_mg")
        if strength is None:
            m = re.search(r"\b(\d{2,4})\s*mg\b", text)
            if m:
                strength = int(m.group(1))

        child_keywords = ["trẻ", "tre", "nhi", "pediatric", "trẻ em", "tre em"]
        # Chỉ coi là nhi khoa nếu có tuổi < 16 HOẶC có từ khóa trẻ em, 
        # và KHÔNG ĐƯỢC có từ khóa mang thai để tránh nhầm lẫn với thai nhi.
        is_pediatric = (isinstance(age, int) and age < 16) or (any(k in text for k in child_keywords) and "mang thai" not in text)

        alerts = []
        block_recommendation = False
        severity = SeverityLevel.LEVEL_1_INFO

        med_names = [str(m.get("normalized_name", "")).lower() for m in meds]
        has_paracetamol = any(k in " ".join(med_names) for k in ["paracetamol", "acetaminophen", "efferalgan"])

        if is_pediatric and weight is None:
            alerts.append("Thiếu cân nặng của trẻ nên chưa thể tính liều an toàn chính xác.")
            severity = max(severity, SeverityLevel.LEVEL_2_CAUTION)

        if is_pediatric and has_paracetamol and isinstance(strength, int) and strength >= 500:
            alerts.append("Trẻ em dùng hàm lượng 500mg có nguy cơ quá liều, cần ưu tiên dùng dạng siro hoặc gói bột theo cân nặng.")
            block_recommendation = True
            severity = max(severity, SeverityLevel.LEVEL_4_CONTRAINDICATED)

        if is_pediatric and any(k in text for k in ["bẻ", "chia đôi", "nghiền", "viên nén người lớn"]):
            alerts.append("Không khuyến nghị bẻ hoặc chia viên thuốc người lớn cho trẻ em vì nguy cơ sai liều.")
            block_recommendation = True
            severity = max(severity, SeverityLevel.LEVEL_4_CONTRAINDICATED)

        return {
            "is_pediatric": is_pediatric,
            "alerts": alerts,
            "block_recommendation": block_recommendation,
            "severity": int(severity),
            "age_years": age,
            "weight_kg": weight,
        }

    async def process(self, request: ChatRequest) -> ChatResponse:
        context = request.context or {}
        collected = context.get("collected_data", {})
        medication_profile = context.get("medication_profile", {})
        assessment = self.assess(request, collected, medication_profile)

        if assessment["alerts"]:
            severity = SeverityLevel(assessment["severity"])
            message = "\n".join(["Đánh giá an toàn nhi khoa:"] + [f"- {w}" for w in assessment["alerts"]])
            if assessment["block_recommendation"]:
                message += "\n\nTôi tạm thời chưa thể đưa ra khuyến nghị dùng thuốc này khi chưa có xác nhận từ bác sĩ chuyên khoa."
            return ChatResponse(
                message=message,
                agent_type=self.agent_type,
                severity=severity,
                confidence=1.0,
                warnings=assessment["alerts"],
                metadata={"pediatric_assessment": assessment},
            )

        return ChatResponse(
            message="Thông tin nhi khoa hợp lệ. Chuyển tiếp cho Agent chuyên môn.",
            agent_type=self.agent_type,
            severity=SeverityLevel.LEVEL_1_INFO,
            confidence=1.0,
            metadata={"pediatric_assessment": assessment}
        )
