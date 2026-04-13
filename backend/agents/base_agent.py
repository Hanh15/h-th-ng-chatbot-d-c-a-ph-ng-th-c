"""
PHARMACEUTICAL AI ASSISTANT 2.0 - BASE AGENT
Lớp cơ sở cho tất cả các Agent trong hệ thống.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from backend.config import settings
from backend.rag.retriever import get_retriever
from backend.services.safety_engine import get_safety_engine
from backend.services.clarification_service import get_clarification_service
from backend.models.chat import ChatRequest, ChatResponse, AgentType

class BaseAgent(ABC):
    def __init__(self, agent_type: AgentType, name: str):
        self.agent_type = agent_type
        self.name = name
        self.retriever = get_retriever()
        self.safety_engine = get_safety_engine()
        self.clarification_service = get_clarification_service()
        
        # Khởi tạo LLM dùng chung
        self.llm = ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_MODEL,
            temperature=0.1,
            timeout=settings.OPENAI_TIMEOUT_SECONDS,
            max_retries=settings.OPENAI_MAX_RETRIES,
        )

    @abstractmethod
    async def process(self, request: ChatRequest) -> ChatResponse:
        """Hàm xử lý chính của Agent - Bắt buộc triển khai ở lớp con"""
        pass

    async def get_llm_response(self, system_prompt: str, user_query: str) -> str:
        """Giao tiếp với mô hình ngôn ngữ lớn"""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_query)
        ]
        response = await self.llm.ainvoke(messages)
        return response.content

    def format_sources(self, results: List[Dict[str, Any]]) -> List[str]:
        """Trích xuất nguồn từ kết quả RAG"""
        return self.retriever.extract_sources(results)

    def build_style_instruction(self, user_text: str) -> str:
        return (
            "NGUYÊN TẮC XƯNG HÔ:\n"
            "- Luôn xưng 'Tôi' (hệ thống) và gọi người dùng là 'Bạn'.\n"
            "- Giữ giọng tự nhiên, chuyên nghiệp, ngắn gọn."
        )

    def build_clarification_message(self, clarification: Dict[str, Any], user_text: str = "") -> str:
        """Sinh câu hỏi làm rõ với văn phong chuyên nghiệp."""
        speaker = "Tôi"
        addressee = "Bạn"
        
        if clarification.get("message"):
            # Clean up old styles if they exist in service message
            message = clarification["message"]
            message = message.replace("Con ", f"{speaker} ").replace("con ", f"{speaker.lower()} ")
            message = message.replace(" bác", f" {addressee}")
            message = message.replace("Bác", addressee)
            message = message.replace(" ạ", "")
            return message

        mode = clarification.get("mode")
        if mode == "hypothesis_confirmation":
            hypotheses = clarification.get("hypotheses", [])
            if hypotheses:
                lines = [
                    f"Để {speaker.lower()} kiểm tra an toàn chính xác, {addressee.lower()} giúp {speaker.lower()} xác nhận tên thuốc có đúng là:",
                ]
                for h in hypotheses[:3]:
                    name = h.get("name", "không rõ")
                    confidence = h.get("confidence")
                    if confidence is not None:
                        lines.append(f"- {name} (độ tin cậy: {int(confidence * 100)}%)")
                    else:
                        lines.append(f"- {name}")
                lines.append(f"Nếu chưa đúng, {addressee.lower()} mô tả thêm màu sắc, hình dạng và ký hiệu in trên viên thuốc giúp {speaker.lower()}.")
                return "\n".join(lines)
            return f"{addressee} vui lòng xác nhận lại tên thuốc hoặc mô tả màu sắc, hình dạng, ký hiệu in trên viên thuốc giúp {speaker.lower()}."

        if mode == "missing_fields":
            missing = clarification.get("missing_fields", [])
            labels = {
                "age_years": "Tuổi người dùng thuốc?",
                "weight_kg": "Cân nặng (kg)?",
                "medication_name": "Tên thuốc hoặc hoạt chất chính?",
                "medication_strength_mg": "Hàm lượng (mg) ghi trên vỏ?",
                "last_dose_within_6h": "Thời điểm dùng liều gần nhất?",
            }
            questions = [labels[f] for f in missing if f in labels]
            if questions:
                return f"{speaker} cần bổ sung thông tin để tư vấn an toàn:\n" + "\n".join(f"- {q}" for q in questions)
            return f"{speaker} cần thêm thông tin để tư vấn đúng liều và đảm bảo an toàn."

        if mode == "missing_drugs":
            return (
                f"{speaker} cần ít nhất 2 tên thuốc để kiểm tra tương tác. "
                f"Nếu {addressee.lower()} không nhớ tên, hãy mô tả đặc điểm viên thuốc (màu, hình, ký hiệu) và hàm lượng."
            )

        return f"{speaker} cần thêm thông tin để tư vấn chính xác và an toàn cho {addressee.lower()}."
