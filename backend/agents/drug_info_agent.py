"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DRUG INFO AGENT
Agent chuyên tra cứu thông tin hoạt chất và công dụng.
"""

from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType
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

        # =========================================================
        # 1. Clarification check
        # =========================================================
        clarification = self.clarification_service.check_request(
            self.agent_type.value,
            request
        )

        if clarification["requires_clarification"]:
            return ChatResponse(
                message=self.build_clarification_message(
                    clarification,
                    request.message
                ),
                agent_type=self.agent_type,
                confidence=1.0,
                metadata=clarification["metadata"],
            )

        collected = clarification.get("collected_data", {})
        enriched_query = clarification.get("enriched_message", request.message)

        # =========================================================
        # 2. Extract + normalize drug name
        # =========================================================
        detected_drugs = (
            collected.get("detected_drugs")
            or self.safety_engine.scan_text_for_drugs(request.message)
        )

        if not detected_drugs:
            return ChatResponse(
                message=(
                    "Tôi có thể hỗ trợ tra cứu thông tin thuốc, liều dùng, tác dụng phụ "
                    "và cảnh báo an toàn. Bạn hãy nhập tên thuốc cụ thể, ví dụ: "
                    "'Paracetamol là gì?'"
                ),
                agent_type=self.agent_type,
                confidence=0.6,
                sources=[],
                metadata={
                    **clarification.get("metadata", {}),
                    "reason": "no_drug_detected",
                },
            )

        raw_name = detected_drugs[0]
        normalized_name = self.mapping_service.normalize_drug_name(raw_name)

        if not normalized_name:
            return ChatResponse(
                message=(
                    "Tôi chưa xác định được tên thuốc cụ thể. Bạn hãy nhập rõ tên thuốc, "
                    "ví dụ: 'Ibuprofen là gì?'"
                ),
                agent_type=self.agent_type,
                confidence=0.6,
                sources=[],
                metadata={
                    **clarification.get("metadata", {}),
                    "reason": "normalization_failed",
                },
            )

        # =========================================================
        # 3. Hybrid RAG retrieval
        # =========================================================
        try:
            hybrid_results = self.retriever.retrieve_hybrid(
                drug_name=normalized_name,
                query=enriched_query,
                top_k=3
            )
        except Exception as e:
            print("ERROR RETRIEVER:", e)
            hybrid_results = {"vector_results": []}

        vector_results = hybrid_results.get("vector_results", [])

        if not vector_results:
            return ChatResponse(
                message=(
                    f"Xin lỗi, tôi không tìm thấy thông tin về hoạt chất '{normalized_name}' "
                    "trong cơ sở dữ liệu hiện tại."
                ),
                agent_type=self.agent_type,
                confidence=0.0,
                sources=[],
                metadata={
                    **clarification.get("metadata", {}),
                    "normalized_name": normalized_name,
                    "reason": "no_data_found",
                }
            )

        try:
            context = self.retriever.format_hybrid_context(hybrid_results)
        except Exception as e:
            print("ERROR FORMAT CONTEXT:", e)
            context = ""

        if not context:
            return ChatResponse(
                message=(
                    f"Tôi đã nhận diện được thuốc '{normalized_name}', nhưng hiện chưa tổng hợp "
                    "được ngữ cảnh dữ liệu để trả lời an toàn."
                ),
                agent_type=self.agent_type,
                confidence=0.3,
                sources=self.format_sources(vector_results),
                metadata={
                    **clarification.get("metadata", {}),
                    "normalized_name": normalized_name,
                    "reason": "empty_context",
                }
            )

        # =========================================================
        # 4. LLM Generation - production format
        # =========================================================
        system_prompt = (
            "Bạn là một dược sĩ lâm sàng tại Việt Nam.\n\n"

            "Trả lời theo đúng format sau:\n\n"

            "1. Có dùng được không:\n"
            "- Trả lời rõ: Có / Không / Cần thận trọng\n\n"

            "2. Liều dùng:\n"
            "- Bullet ngắn gọn\n\n"

            "3. Cảnh báo:\n"
            "- Các nguy cơ quan trọng\n\n"

            "4. Khi cần đi khám:\n"
            "- Dấu hiệu nguy hiểm cần gặp bác sĩ\n\n"

            "YÊU CẦU:\n"
            "- Ngắn gọn\n"
            "- Rõ ràng\n"
            "- Dễ hiểu\n"
            "- Không lan man\n"
            "- Không giải thích cơ chế nếu không cần\n"
            "- Không bịa thông tin ngoài ngữ cảnh\n\n"

            f"NGỮ CẢNH:\n{context}"
        )

        try:
            answer = await self.get_llm_response(system_prompt, enriched_query)
        except Exception as e:
            print("ERROR LLM:", e)
            answer = (
                "1. Có dùng được không:\n"
                "- Cần thận trọng\n\n"
                "2. Liều dùng:\n"
                "- Hiện hệ thống chưa tạo được phản hồi chi tiết\n\n"
                "3. Cảnh báo:\n"
                "- Không nên tự dùng thuốc khi chưa đủ thông tin\n\n"
                "4. Khi cần đi khám:\n"
                "- Nếu triệu chứng nặng hoặc kéo dài, bạn nên gặp bác sĩ hoặc dược sĩ"
            )

        # =========================================================
        # 5. Build response
        # =========================================================
        confidence = (
            vector_results[0].get("similarity", 0.5)
            if vector_results else 0.5
        )

        sources = self.format_sources(vector_results)

        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            confidence=confidence,
            sources=sources,
            metadata={
                **clarification.get("metadata", {}),
                "num_chunks": len(vector_results),
                "normalized_name": normalized_name,
            }
        )