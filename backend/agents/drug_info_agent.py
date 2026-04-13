"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DRUG INFO AGENT
Agent chuyên tra cứu thông tin hoạt chất và công dụng.
"""
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel
from backend.services.mapping_service import get_mapping_service

class DrugInfoAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.DRUG_INFO,
            name="Chuyên gia Thông tin Thuốc"
        )
        self.mapping_service = get_mapping_service()

    async def process(self, request: ChatRequest) -> ChatResponse:
        print(f"LOG: DrugInfoAgent is processing: {request.message}")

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
        enriched_query = clarification.get("enriched_message", request.message)
        
        # 1. Trích xuất và chuẩn hóa tên thuốc (Sử dụng Mapping Service thay vì split)
        detected_drugs = collected.get("detected_drugs") or self.safety_engine.scan_text_for_drugs(request.message)
        raw_name = detected_drugs[0] if detected_drugs else ""
        normalized_name = self.mapping_service.normalize_drug_name(raw_name)
        
        # 2. Truy xuất dữ liệu từ Dược điển và Đồ thị (Hybrid Search)
        hybrid_results = self.retriever.retrieve_hybrid(drug_name=normalized_name, query=enriched_query, top_k=3)
        if not hybrid_results["vector_results"]:
            # Thử tìm kiếm với nguyên văn câu hỏi nếu mapping không ra kết quả tốt
            hybrid_results = self.retriever.retrieve_hybrid(drug_name=normalized_name, query=enriched_query, top_k=3)
            
        context = self.retriever.format_hybrid_context(hybrid_results)
        
        if not context:
            return ChatResponse(
                message=f"Xin lỗi, tôi không tìm thấy thông tin về hoạt chất '{normalized_name}' trong cơ sở dữ liệu hiện tại.",
                agent_type=self.agent_type,
                confidence=0.0
            )

        # 3. Tạo phản hồi bằng LLM
        system_prompt = (
            "Bạn là một dược sĩ lâm sàng dày dạn kinh nghiệm tại Việt Nam. "
            "Hãy trả lời câu hỏi của người dùng một cách chính xác, chuyên nghiệp dựa trên ngữ cảnh được cung cấp. "
            "Nếu thông tin không có trong ngữ cảnh, hãy nói rõ là Dược điển không đề cập, tuyệt đối không bịa đặt. "
            "Sử dụng xưng hô trung tính: 'Tôi' (hệ thống) và 'Bạn' (người dùng). "
            "Ngôn ngữ: Tiếng Việt chuẩn y khoa.\n"
            f"NGỮ CẢNH TRÍCH XUẤT:\n{context}"
        )
        
        answer = await self.get_llm_response(system_prompt, enriched_query)
        
        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            confidence=hybrid_results["vector_results"][0]['similarity'] if hybrid_results["vector_results"] else 0.5,
            sources=self.format_sources(hybrid_results["vector_results"]),
            metadata={**clarification.get("metadata", {}), "num_chunks": len(hybrid_results["vector_results"])}
        )
