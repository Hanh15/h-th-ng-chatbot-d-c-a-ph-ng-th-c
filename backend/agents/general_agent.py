"""
PHARMACEUTICAL AI ASSISTANT 2.0 - GENERAL AGENT
Xử lý các câu hỏi chào hỏi hoặc không liên quan đến dược phẩm chuyên sâu.
"""
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType

class GeneralAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.GENERAL,
            name="Trợ lý Tổng quát"
        )

    async def process(self, request: ChatRequest) -> ChatResponse:
        system_prompt = (
            "Bạn là trợ lý AI y tế chuyên nghiệp và khách quan. "
            "Nhiệm vụ của bạn là phản hồi các câu hỏi chào hỏi hoặc câu hỏi phi y tế.\n\n"
            "NGUYÊN TẮC:\n"
            "1. Xưng hô trung tính: 'Tôi' và 'Bạn'.\n"
            "2. Trả lời ngắn gọn, lịch sự.\n"
            "3. Nếu người dùng hỏi vấn đề phi y tế, hãy hướng dẫn họ quay lại chủ đề sức khỏe một cách khéo léo."
        )
        
        answer = await self.get_llm_response(system_prompt, request.message)
        
        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            confidence=1.0
        )

    async def handle_clarification(self, request: ChatRequest, clarification_data: dict) -> ChatResponse:
        """Hàm dùng LLM để đặt câu hỏi làm rõ một cách tự nhiên và chuyên nghiệp"""
        
        mode = clarification_data.get("mode")
        hypotheses = clarification_data.get("hypotheses", [])
        missing_fields = clarification_data.get("missing_fields", [])
        
        system_prompt = (
            "Bạn là một dược sĩ lâm sàng. Bạn cần hỏi người dùng để xác nhận thông tin.\n"
            "NGUYÊN TẮC XƯNG HÔ: Sử dụng 'Tôi' (hệ thống) và 'Bạn' (người dùng). Không dùng 'bác', 'con', 'anh', 'chị', 'ạ'.\n\n"
            "CÁCH HỎI:\n"
            "- Không được máy móc. Hãy thừa nhận nội dung người dùng vừa nói.\n"
            "- Nếu là xác nhận thuốc (hypothesis): Hãy hỏi bạn xem có đúng là thuốc đó không để đảm bảo an toàn.\n"
            "- Nếu là thiếu thông tin (missing fields): Hãy giải thích tại sao cần thông tin đó (VD: để tính liều chính xác).\n\n"
            f"DỮ LIỆU CẦN XÁC NHẬN: Mode={mode}, Hypotheses={hypotheses}, Missing={missing_fields}"
        )
        
        answer = await self.get_llm_response(system_prompt, request.message)
        
        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            confidence=1.0,
            metadata=clarification_data.get("metadata", {})
        )
