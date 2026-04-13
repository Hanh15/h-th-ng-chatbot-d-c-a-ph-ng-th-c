"""
PHARMACEUTICAL AI ASSISTANT 2.0 - TRIAGE RISK AGENT
Phân loại mức độ nguy cấp dựa trên triệu chứng và thuốc đang dùng.
"""
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel
import unicodedata

class TriageAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.TRIAGE_RISK,
            name="Chuyên gia Phân loại Nguy cơ"
        )
        self.red_flags = [
            "khó thở", "tức ngực", "đau ngực", "ngất", "co giật", 
            "phát ban toàn thân", "sưng mặt", "sưng lưỡi", "nôn ra máu", "đi ngoài phân đen"
        ]
        self.urgent_flags = [
            "sốt cao", "nôn nhiều", "đau bụng dữ dội", "mệt lả", "không ăn uống được", "lừ đừ"
        ]

    def _normalize_vietnamese(self, text: str) -> str:
        decomposed = unicodedata.normalize("NFD", text or "")
        no_diacritics = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
        return no_diacritics.lower()

    def assess(self, text: str, medication_profile: dict | None = None) -> dict:
        lower = (text or "").lower()
        normalized = self._normalize_vietnamese(text)
        medication_profile = medication_profile or {}

        detected_emergency = [
            flag for flag in self.red_flags
            if flag in lower or self._normalize_vietnamese(flag) in normalized
        ]
        if any(k in lower or self._normalize_vietnamese(k) in normalized for k in ["tự tử", "uống quá liều", "quá liều", "overdose"]):
            detected_emergency.append("nguy cơ quá liều/tự hại")

        if detected_emergency:
            return {
                "risk_level": "emergency",
                "severity": int(SeverityLevel.LEVEL_5_FATAL),
                "detected_flags": detected_emergency,
                "recommendation": "Cần gọi cấp cứu 115 hoặc đến khoa Cấp cứu gần nhất ngay lập tức.",
            }

        detected_urgent = [
            flag for flag in self.urgent_flags
            if flag in lower or self._normalize_vietnamese(flag) in normalized
        ]
        if detected_urgent:
            return {
                "risk_level": "urgent",
                "severity": int(SeverityLevel.LEVEL_3_MODERATE),
                "detected_flags": detected_urgent,
                "recommendation": "Nên đi khám trong ngày để được đánh giá trực tiếp.",
            }

        return {
            "risk_level": "routine",
            "severity": int(SeverityLevel.LEVEL_1_INFO),
            "detected_flags": [],
            "recommendation": "Chưa phát hiện dấu hiệu cấp cứu tức thì.",
        }

    async def process(self, request: ChatRequest) -> ChatResponse:
        triage = self.assess(request.message, (request.context or {}).get("medication_profile", {}))
        if triage["risk_level"] == "emergency":
            msg = (
                f"DỰA TRÊN TRIỆU CHỨNG MÔ TẢ ({', '.join(triage['detected_flags'])}):\n\n"
                "ĐÂY LÀ TÌNH TRẠNG CẤP CỨU Y TẾ KHẨN CẤP. Bạn cần:\n"
                "1. NGỪNG NGAY mọi loại thuốc đang dùng.\n"
                "2. GỌI CẤP CỨU 115 hoặc đến ngay Bệnh viện gần nhất.\n"
                "Tuyệt đối không tự điều trị tại nhà trong lúc này."
            )
            return ChatResponse(
                message=msg,
                agent_type=self.agent_type,
                severity=SeverityLevel.LEVEL_5_FATAL,
                confidence=1.0,
                warnings=["Triệu chứng đe dọa tính mạng phát hiện"],
                metadata={"triage_risk": triage},
            )

        if triage["risk_level"] == "urgent":
            return ChatResponse(
                message="Có dấu hiệu cần khám sớm trong ngày để đảm bảo an toàn.",
                agent_type=self.agent_type,
                severity=SeverityLevel.LEVEL_3_MODERATE,
                confidence=1.0,
                metadata={"triage_risk": triage},
            )

        return ChatResponse(
            message="Chưa phát hiện dấu hiệu cấp cứu khẩn cấp.",
            agent_type=self.agent_type,
            severity=SeverityLevel.LEVEL_1_INFO,
            confidence=1.0,
            metadata={"triage_risk": triage}
        )
