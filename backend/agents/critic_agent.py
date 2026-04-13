"""
PHARMACEUTICAL AI ASSISTANT 2.0 - CRITIC AGENT (ADVERSARIAL REVIEW)
Agent đóng vai chuyên gia thẩm định, kiểm tra chéo câu trả lời của các Agent khác.
"""
from typing import Dict, Any, List, Optional
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel

class CriticAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.SAFETY_MONITOR,
            name="Hội đồng Thẩm định Y khoa"
        )

    async def process(self, request: ChatRequest) -> ChatResponse:
        """Triển khai bắt buộc từ BaseAgent nhưng CriticAgent ưu tiên dùng method review() trong pipeline"""
        return ChatResponse(
            message="Tôi là Agent thẩm định, tôi không trả lời trực tiếp.",
            agent_type=self.agent_type
        )

    async def review(self, original_request: ChatRequest, assistant_response: ChatResponse) -> Dict[str, Any]:
        """
        Thẩm định câu trả lời.
        Trả về: {"is_valid": bool, "reason": str, "critical_fix": Optional[str]}
        """
        if assistant_response.metadata.get("requires_clarification"):
            return {"is_valid": True, "reason": ""}

        print(f"LOG: CriticAgent is reviewing response for: {assistant_response.agent_type}")

        system_prompt = (
            "Bạn là một Dược sĩ Trưởng thẩm định. Hãy soi xét câu trả lời của AI dựa trên các tiêu chí:\n"
            "1. Tên thuốc: Có chính xác không?\n"
            "2. Con số: Liều dùng có khớp với Dược điển trong nguồn tham chiếu không?\n"
            "3. An toàn: Có bỏ sót cảnh báo quan trọng (mang thai, gan, thận) không?\n\n"
            f"NGUỒN THAM CHIẾU: {assistant_response.sources}\n"
            f"CÂU TRẢ LỜI CỦA AI: {assistant_response.message}\n\n"
            "YÊU CẦU: Trả về JSON.\n"
            "{\n"
            "  \"is_valid\": false nếu có lỗi sai về y khoa hoặc thiếu cảnh báo nặng,\n"
            "  \"reason\": \"Ghi chú ngắn gọn về lỗi (chỉ dùng cho log nội bộ)\",\n"
            "  \"critical_fix\": \"Câu bổ sung chuyên môn ngắn gọn để chèn vào phản hồi (ví dụ: 'Lưu ý: Liều tối đa 4g/ngày')\"\n"
            "}"
        )

        try:
            review_json = await self.get_llm_json_response(system_prompt, original_request.message)
            return review_json
        except Exception as e:
            print(f"ERROR: Critic review failed: {e}")
            return {"is_valid": True, "reason": "Review system temporary unavailable"}

    async def get_llm_json_response(self, system_prompt: str, user_query: str) -> Dict[str, Any]:
        from langchain_core.messages import SystemMessage, HumanMessage
        import json
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Câu hỏi người dùng: {user_query}")
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        
        # Làm sạch các ký tự không phải JSON
        content = content.strip()
        if not content.startswith("{"):
            start = content.find("{")
            end = content.rfind("}")
            if start != -1 and end != -1:
                content = content[start:end+1]

        return json.loads(content)
