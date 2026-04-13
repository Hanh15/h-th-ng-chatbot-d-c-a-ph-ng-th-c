"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DOSAGE ADVISOR AGENT
Agent chuyên trách tư vấn liều dùng dựa trên đối tượng bệnh nhân và dữ liệu Dược điển.
"""
import math
from backend.agents.base_agent import BaseAgent
from backend.models.chat import ChatRequest, ChatResponse, AgentType, SeverityLevel
from backend.services.mapping_service import get_mapping_service

class DosageAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_type=AgentType.DOSAGE_ADVISOR,
            name="Chuyên gia Liều dùng"
        )
        self.mapping_service = get_mapping_service()

    async def process(self, request: ChatRequest) -> ChatResponse:
        print(f"LOG: DosageAgent is processing: {request.message}")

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
        
        # 1. Chuẩn hóa tên thuốc
        detected_drugs = collected.get("detected_drugs") or self.safety_engine.scan_text_for_drugs(request.message)
        raw_name = detected_drugs[0] if detected_drugs else ""
        normalized_name = self.mapping_service.normalize_drug_name(raw_name)

        # Ưu tiên nhánh deterministic cho Paracetamol/Efferalgan để tránh câu trả lời mơ hồ.
        deterministic = self._build_paracetamol_dosage(collected, normalized_name, raw_name, request.message)
        if deterministic:
            return ChatResponse(
                message=deterministic,
                agent_type=self.agent_type,
                severity=SeverityLevel.LEVEL_2_CAUTION,
                confidence=0.95,
                metadata=clarification.get("metadata", {})
            )
        
        # 2. Truy xuất RAG ưu tiên mục 'Liều lượng và cách dùng'
        hybrid_results = self.retriever.retrieve_hybrid(drug_name=normalized_name, query=enriched_query, top_k=3, section="Liều lượng và cách dùng")
        if not hybrid_results["vector_results"]:
            hybrid_results = self.retriever.retrieve_hybrid(drug_name=normalized_name, query=f"Liều dùng {normalized_name}", top_k=3)
            
        context = self.retriever.format_hybrid_context(hybrid_results)
        
        if not context:
            return ChatResponse(
                message=f"Tôi không tìm thấy hướng dẫn liều dùng cụ thể cho {normalized_name} trong Dược điển. Bạn vui lòng tham khảo ý kiến bác sĩ.",
                agent_type=self.agent_type,
                confidence=0.0
            )

        # 3. Tạo phản hồi thấu cảm và chi tiết
        system_prompt = (
            "Bạn là một dược sĩ lâm sàng dày dạn kinh nghiệm. Hãy hướng dẫn liều dùng thuốc dựa TRÊN NGỮ CẢNH DƯỢC ĐIỂN.\n\n"
            "CÁC RÀO CẢN BẮT BUỘC (TUÂN THỦ TUYỆT ĐỐI):\n"
            "1. KHÔNG BAO GIỜ khuyên bẻ đôi, chia nhỏ viên nén/viên sủi của người lớn (500mg) cho trẻ em. Hãy yêu cầu dùng dạng bào chế dành riêng cho trẻ em (gói bột 80mg, 150mg, 250mg hoặc siro).\n"
            "2. Luôn kiểm tra liều tối đa trong 24 giờ. Nếu người dùng hỏi về liều vượt ngưỡng, phải cảnh báo nguy cơ ngộ độc gan/thận.\n"
            "3. Phải phân biệt rõ ràng liều lượng cho người lớn và trẻ em.\n"
            "4. Luôn nhắc nhở về khoảng cách giữa các lần uống (ví dụ: cách nhau ít nhất 4-6 giờ).\n"
            "5. Tuyệt đối không tự bịa ra con số nếu ngữ cảnh không đề cập.\n"
            "6. Luôn có câu kết: 'Liều dùng này mang tính chất tham khảo dựa trên Dược điển, cần được bác sĩ điều trị xác nhận'.\n\n"
            f"NGỮ CẢNH DƯỢC ĐIỂN VÀ ĐỒ THỊ:\n{context}"
        )
        
        answer = await self.get_llm_response(system_prompt, enriched_query)
        
        return ChatResponse(
            message=answer,
            agent_type=self.agent_type,
            confidence=hybrid_results["vector_results"][0]['similarity'] if hybrid_results["vector_results"] else 0.5,
            sources=self.format_sources(hybrid_results["vector_results"]),
            metadata=clarification.get("metadata", {})
        )

    def _build_paracetamol_dosage(self, collected: dict, normalized_name: str, raw_name: str = "", user_text: str = "") -> str:
        medication = (normalized_name or "").lower()
        raw_medication = (raw_name or "").lower()
        collected_medication = str(collected.get("medication_name", "")).lower()

        is_paracetamol_like = any(
            k in medication or k in raw_medication or k in collected_medication
            for k in ["paracetamol", "acetaminophen", "efferalgan"]
        )
        if not is_paracetamol_like:
            return ""

        try:
            age = int(collected.get("age_years"))
            weight = float(collected.get("weight_kg"))
        except Exception:
            return ""

        strength_raw = collected.get("medication_strength_mg")
        strength = int(strength_raw) if strength_raw is not None else None
        tablet_count = collected.get("tablet_count_per_dose")

        dose_min = 10 * weight
        dose_max = 15 * weight
        daily_max = 60 * weight
        speaker = "Tôi"
        addressee = "Bạn"

        lines = [
            f"{speaker} đã tính theo cân nặng {weight:.0f}kg (tuổi {age}):",
            f"1. Liều mỗi lần: {math.floor(dose_min)}-{math.ceil(dose_max)}mg paracetamol.",
            "2. Khoảng cách liều: mỗi 4-6 giờ khi còn sốt.",
            f"3. Tối đa trong 24 giờ: không vượt quá {math.floor(daily_max)}mg.",
        ]

        if age < 12 and strength is not None and strength >= 500:
            lines.extend([
                "",
                "CẢNH BÁO QUAN TRỌNG:",
                "- Viên 500mg là hàm lượng cao với trẻ em, không nên tự dùng theo liều người lớn.",
                "- Nên ưu tiên dạng dành cho trẻ (siro/gói bột 80mg, 150mg, 250mg) để chia liều chính xác.",
                f"- Nếu chỉ có viên 500mg, {addressee} nên trao đổi trực tiếp bác sĩ/dược sĩ trước khi dùng.",
            ])
        elif strength is not None:
            tablets_min = dose_min / strength
            tablets_max = dose_max / strength
            lines.extend([
                f"- Với hàm lượng {strength}mg: tương đương khoảng {tablets_min:.2f}-{tablets_max:.2f} viên/gói mỗi lần.",
                "- Nên làm tròn theo dạng bào chế thực tế và hướng dẫn trên nhãn thuốc.",
            ])
        else:
            lines.extend([
                "- Chưa có hàm lượng (mg) nên tôi tạm tư vấn theo mg/kg để đảm bảo an toàn.",
                "- Bạn hãy xem trên vỏ thuốc có ghi bao nhiêu mg/viên để tôi đổi ra số viên chính xác hơn.",
            ])
            if tablet_count is not None:
                lines.append(
                    f"- Bạn đang dùng khoảng {tablet_count} viên/lần; tôi chưa thể xác nhận tính chính xác khi chưa rõ hàm lượng mg mỗi viên."
                )

        lines.extend([
            "",
            "Dấu hiệu cần đi khám ngay: bé nôn nhiều, lừ đừ, đau bụng, vàng da hoặc sốt kéo dài.",
            "Liều dùng này mang tính chất tham khảo dựa trên Dược điển, cần được bác sĩ điều trị xác nhận.",
        ])
        return "\n".join(lines)
