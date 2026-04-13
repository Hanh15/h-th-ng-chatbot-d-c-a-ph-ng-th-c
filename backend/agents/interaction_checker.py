"""
PHARMACEUTICAL AI ASSISTANT 2.0 - INTERACTION CHECKER AGENT
Kiểm tra tương tác thuốc với văn phong gần gũi, thấu cảm và chuyên nghiệp.
"""
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel
from backend.services.safety_engine import get_safety_engine
from backend.services.clarification_service import get_clarification_service

class InteractionAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.INTERACTION_CHECKER,
            name="Chuyên gia Tương tác Thuốc"
        )
        self.safety_engine = get_safety_engine()
        self.clarification_service = get_clarification_service()

    async def process(self, request: ChatRequest) -> ChatResponse:
        print(f"LOG: InteractionAgent is checking for: {request.message}")

        clarification = self.clarification_service.check_request(self.agent_type.value, request)
        if clarification["requires_clarification"]:
            return ChatResponse(
                message=self.build_clarification_message(clarification, request.message),
                agent_type=self.agent_type,
                severity=SeverityLevel.LEVEL_2_CAUTION,
                confidence=1.0,
                metadata=clarification["metadata"],
            )
        collected = clarification.get("collected_data", {})
        
        # 1. Trích xuất tên thuốc
        detected_drugs = collected.get("detected_drugs") or self.safety_engine.scan_text_for_drugs(request.message)
        
        # 2. Kiểm tra an toàn bằng Rule Engine trước
        is_safe, hard_warnings, severity = self.safety_engine.check_interaction(detected_drugs)
        
        # 3. Truy xuất thêm ngữ cảnh từ Dược điển (Hybrid Search với thuốc đầu tiên tìm thấy)
        primary_drug = detected_drugs[0] if detected_drugs else request.message
        hybrid_results = self.retriever.retrieve_hybrid(drug_name=primary_drug, query=request.message, top_k=3)
        context = self.retriever.format_hybrid_context(hybrid_results)
        
        # 4. Tạo prompt với văn phong trung tính và chuyên nghiệp
        system_prompt = (
            "Bạn là một dược sĩ lâm sàng dày dạn kinh nghiệm. "
            "Mục tiêu của bạn là giúp người dùng hiểu về các rủi ro khi dùng thuốc một cách khách quan và chính xác.\n\n"
            "NGUYÊN TẮC TRẢ LỜI:\n"
            "1. Xưng hô trung tính: 'Tôi' (hệ thống) và 'Bạn' (người dùng).\n"
            "2. Giải thích rõ ràng cơ chế tương tác thuốc một cách khoa học nhưng dễ hiểu.\n"
            "3. Luôn đưa ra lời khuyên hành động cụ thể dựa trên y văn.\n"
            "4. Tuyệt đối tuân thủ các cảnh báo an toàn được cung cấp.\n\n"
            f"CẢNH BÁO AN TOÀN CỨNG: {hard_warnings if not is_safe else 'Không có'}\n"
            f"NGỮ CẢNH DƯỢC ĐIỂN VÀ ĐỒ THỊ:\n{context}"
        )
        
        answer = await self.get_llm_response(system_prompt, request.message)
        
        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            severity=severity,
            confidence=0.9 if hard_warnings else (hybrid_results["vector_results"][0]['similarity'] if hybrid_results["vector_results"] else 0.5),
            sources=self.format_sources(hybrid_results["vector_results"]),
            warnings=hard_warnings,
            metadata=clarification.get("metadata", {})
        )
