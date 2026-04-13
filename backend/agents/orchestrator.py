"""
PHARMACEUTICAL AI ASSISTANT 2.0 - LANGGRAPH ORCHESTRATOR
Bộ não điều phối thông minh các Agent chuyên trách.
"""
from typing import Dict, Any, List
from pathlib import Path
from langgraph.graph import StateGraph, END
from backend.models.chat import AgentState, AgentType, ChatRequest, ChatResponse, SeverityLevel
from backend.agents.drug_info_agent import DrugInfoAgent
from backend.agents.interaction_checker import InteractionAgent
from backend.agents.dosage_advisor import DosageAgent
from backend.agents.general_agent import GeneralAgent
from backend.agents.reconciliation_agent import ReconciliationAgent
from backend.agents.pediatric_agent import PediatricSafetyAgent
from backend.agents.triage_agent import TriageAgent
from backend.agents.critic_agent import CriticAgent
from backend.services.reward_model import get_evaluator
from backend.services.redaction_service import get_redactor
from backend.config import settings

from backend.services.safety_engine import get_safety_engine
from backend.services.clarification_service import get_clarification_service

class Orchestrator:
    def __init__(self):
        self.drug_info_agent = DrugInfoAgent()
        self.interaction_agent = InteractionAgent()
        self.dosage_agent = DosageAgent()
        self.general_agent = GeneralAgent()
        self.reconciliation_agent = ReconciliationAgent()
        self.pediatric_agent = PediatricSafetyAgent()
        self.triage_agent = TriageAgent()
        self.critic_agent = CriticAgent()
        self.evaluator = get_evaluator()
        self.safety_engine = get_safety_engine()
        self.redactor = get_redactor()
        self.clarification_service = get_clarification_service()

        # Xây dựng Graph
        workflow = StateGraph(AgentState)

        # Thêm các Node
        workflow.add_node("classify_intent", self.node_classify_intent)
        workflow.add_node("check_clarification", self.node_check_clarification)
        workflow.add_node("drug_info", self.node_drug_info)
        workflow.add_node("interaction_check", self.node_interaction_check)
        workflow.add_node("dosage_advisor", self.node_dosage_advisor)
        workflow.add_node("general", self.node_general)
        workflow.add_node("adversarial_review", self.node_adversarial_review)
        workflow.add_node("safety_guardrail", self.node_safety_guardrail)
        workflow.add_node("evaluate", self.node_evaluate)

        # Thiết lập Entry Point
        workflow.set_entry_point("classify_intent")

        # Quy tắc rẽ nhánh chính
        workflow.add_edge("classify_intent", "check_clarification")

        workflow.add_conditional_edges(
            "check_clarification",
            self.route_after_clarification,
            {
                "ask_user": "general", # Node general sẽ xử lý việc đặt câu hỏi lễ phép
                "drug_info": "drug_info",
                "interaction_check": "interaction_check",
                "dosage_advisor": "dosage_advisor",
                "general": "general"
            }
        )

        workflow.add_edge("drug_info", "adversarial_review")
        workflow.add_edge("interaction_check", "adversarial_review")
        workflow.add_edge("dosage_advisor", "adversarial_review")
        workflow.add_edge("general", "adversarial_review")
        
        workflow.add_edge("adversarial_review", "safety_guardrail")
        workflow.add_edge("safety_guardrail", "evaluate")
        workflow.add_edge("evaluate", END)

        # Compile
        self.graph = workflow.compile()

    def _normalize_graph_intent(self, intent: str) -> str:
        if intent == "interaction_checker":
            return "interaction_check"
        return intent

    def _to_service_intent(self, intent: str) -> str:
        if intent == "interaction_check":
            return "interaction_checker"
        return intent

    def _fast_intent_classify(self, text: str) -> str:
        msg = (text or "").lower()

        pregnancy_markers = [
            "mang thai", "thai ky", "thai kỳ", "co bau", "có bầu", "cho con bú", "cho con bu",
        ]
        safety_question_markers = [
            "anh huong", "ảnh hưởng", "an toan", "an toàn", "co duoc khong", "có được không", "nguy hiem", "nguy hiểm",
        ]

        interaction_markers = [
            "uống chung", "uong chung", "tương tác", "tuong tac", "kết hợp", "ket hop",
            "uống thêm", "uong them", "dung chung", "dùng chung", "dung them", "dùng thêm",
        ]
        dosage_markers = [
            "liều", "lieu", "mg", "ml", "viên", "vien", "mỗi ngày", "moi ngay", "trẻ", "tre", "kg", "tuổi", "tuoi",
        ]
        drug_info_markers = [
            "công dụng", "cong dung", "chỉ định", "chi dinh", "tác dụng", "tac dung", "là gì", "la gi",
        ]

        # Ưu tiên cao: câu hỏi an toàn khi mang thai/cho con bú nên vào luồng thông tin thuốc.
        if any(m in msg for m in pregnancy_markers) and any(m in msg for m in safety_question_markers):
            return "drug_info"

        if self._is_explicit_interaction_request(msg):
            return "interaction_check"

        # Câu hỏi "có được không/ảnh hưởng không" nhưng không có tín hiệu tương tác rõ ràng
        # thì ưu tiên vào luồng thông tin thuốc thay vì kéo sang kiểm tra tương tác.
        if any(m in msg for m in safety_question_markers):
            return "drug_info"

        if any(m in msg for m in dosage_markers):
            return "dosage_advisor"
        if any(m in msg for m in drug_info_markers):
            return "drug_info"
        return ""

    def _is_explicit_interaction_request(self, msg: str) -> bool:
        strong_markers = ["tương tác", "tuong tac", "uống chung", "uong chung", "dùng chung", "dung chung", "kết hợp", "ket hop"]
        add_on_markers = ["uống thêm", "uong them", "dùng thêm", "dung them"]

        if any(m in msg for m in strong_markers):
            return True

        # Trường hợp "đang dùng X, uống thêm Y" cũng là bài toán tương tác.
        if any(m in msg for m in add_on_markers) and any(k in msg for k in ["đang", "dang", "thuốc", "thuoc", "viên", "vien"]):
            return True

        return False

    def _is_explicit_dosage_request(self, text: str) -> bool:
        msg = (text or "").lower()
        markers = [
            "liều", "lieu", "bao nhiêu", "bao nhieu", "mấy viên", "may vien",
            "uống mấy", "uong may", "mg", "ml", "mỗi ngày", "moi ngay", "cách dùng", "cach dung",
        ]
        non_dosage_markers = [
            "ảnh hưởng", "anh huong", "có sao không", "co sao khong", "an toàn", "an toan", "nguy hiểm", "nguy hiem",
        ]

        has_dosage = any(m in msg for m in markers)
        has_non_dosage = any(m in msg for m in non_dosage_markers)
        if has_non_dosage and not has_dosage:
            return False
        return True

    async def node_classify_intent(self, state: AgentState) -> Dict[str, Any]:
        req = state["request"]
        print(f"LOG: Classifying intent for: {req.message}")

        context = req.context or {}
        clarification_ctx = context.get("clarification_context", {})
        pending_intent = clarification_ctx.get("pending_intent")
        if context.get("requires_clarification") and pending_intent in ["drug_info", "interaction_checker", "dosage_advisor"]:
            return {"intent": self._normalize_graph_intent(pending_intent)}

        fast_intent = self._fast_intent_classify(req.message)
        if fast_intent:
            return {"intent": fast_intent}
        
        system_prompt = (
            "Bạn là chuyên gia phân loại câu hỏi y tế cho hệ thống dược phẩm.\n"
            "Hãy phân tích câu hỏi người dùng và trả về DUY NHẤT một nhãn phù hợp:\n"
            "- drug_info: Hỏi về định nghĩa, công dụng, cơ chế, chỉ định của thuốc.\n"
            "- interaction_check: Hỏi về việc uống chung các thuốc hoặc tương tác.\n"
            "- dosage_advisor: Hỏi về liều lượng, cách dùng, đối tượng sử dụng.\n"
            "- general: Các câu hỏi chào hỏi, không liên quan y tế hoặc quá mơ hồ.\n\n"
            "Chỉ trả về 1 từ duy nhất."
        )
        
        try:
            intent = await self.general_agent.get_llm_response(system_prompt, req.message)
            intent = intent.strip().lower()
            valid_intents = ["drug_info", "interaction_check", "dosage_advisor", "general"]
            if intent not in valid_intents:
                if "liều" in intent or "mg" in intent or "kg" in intent or "viên" in intent: intent = "dosage_advisor"
                elif "tương tác" in intent or "chung" in intent: intent = "interaction_check"
                else: intent = "general"
        except Exception as e:
            print(f"ERROR: Intent classification failed: {e}")
            intent = "general"
            
        return {"intent": intent}

    async def node_check_clarification(self, state: AgentState) -> Dict[str, Any]:
        """Node trung gian kiểm tra xem đã đủ thông tin chưa"""
        intent = state["intent"]
        request = state["request"]
        request.context = request.context or {}
        base_data = request.context.get("collected_data", {})

        # Không hỏi liều khi người dùng đang hỏi mức độ ảnh hưởng/an toàn tổng quát.
        if intent == "dosage_advisor" and not self._is_explicit_dosage_request(request.message):
            intent = "drug_info"
            state["intent"] = "drug_info"

        if intent == "interaction_check" and not self._is_explicit_interaction_request((request.message or "").lower()):
            intent = "drug_info"
            state["intent"] = "drug_info"
        
        # Nhận diện sơ bộ để kiểm tra đổi thuốc
        extracted_temp = self.clarification_service._extract_from_text(request.message)
        new_drug = extracted_temp.get("medication_name")
        
        # LOG: Logic Chống Nhầm Thuốc (Context Reset)
        if new_drug and base_data.get("medication_name"):
            old_drug = base_data["medication_name"]
            norm_new = self.clarification_service.mapping_service.normalize_drug_name(new_drug)
            norm_old = self.clarification_service.mapping_service.normalize_drug_name(old_drug)
            
            if norm_new.lower() != norm_old.lower():
                print(f"LOG: Detected new drug '{norm_new}' (old was '{norm_old}'). Resetting context.")
                base_data = {
                    "age_years": base_data.get("age_years"),
                    "weight_kg": base_data.get("weight_kg")
                }
                request.context["collected_data"] = base_data

        service_intent = self._to_service_intent(intent)
        # Sử dụng hàm async để hỗ trợ bóc tách LLM cho tên hãng/tên thuốc khó
        clarification_result = await self.clarification_service.check_request_async(service_intent, request)
        
        if clarification_result["requires_clarification"]:
            intent_to_agent = {
                "drug_info": AgentType.DRUG_INFO,
                "interaction_check": AgentType.INTERACTION_CHECKER,
                "dosage_advisor": AgentType.DOSAGE_ADVISOR,
            }
            response = ChatResponse(
                message=clarification_result.get("message", "Con cần thêm thông tin để tư vấn an toàn cho bác."),
                agent_type=intent_to_agent.get(intent, AgentType.GENERAL),
                severity=SeverityLevel.LEVEL_2_CAUTION,
                confidence=1.0,
                metadata=clarification_result.get("metadata", {}),
            )
            return {"response": response, "intent": "ask_user"}
        
        # Nếu đủ thông tin, cập nhật enriched_message vào request
        collected_data = clarification_result.get("collected_data", {})
        request.message = clarification_result.get("enriched_message", request.message)

        # --- Precheck pipeline: reconciliation -> pediatric safety -> triage risk ---
        medication_profile = self.reconciliation_agent.reconcile(request, collected_data)
        pediatric_assessment = self.pediatric_agent.assess(request, collected_data, medication_profile)
        triage_risk = self.triage_agent.assess(request.message, medication_profile)

        request.context.update(
            {
                "collected_data": collected_data,
                "medication_profile": medication_profile,
                "pediatric_assessment": pediatric_assessment,
                "triage_risk": triage_risk,
            }
        )

        if triage_risk.get("risk_level") == "emergency":
            response = ChatResponse(
                message=(
                    "Dựa trên thông tin hiện tại, đây có thể là tình huống CẤP CỨU. "
                    "Bạn cần gọi 115 hoặc đến cơ sở y tế gần nhất ngay lập tức."
                ),
                agent_type=AgentType.TRIAGE_RISK,
                severity=SeverityLevel.LEVEL_5_FATAL,
                confidence=1.0,
                warnings=[f"Triệu chứng nguy cơ cao: {', '.join(triage_risk.get('detected_flags', []))}"],
                metadata={
                    "triage_risk": triage_risk,
                    "medication_profile": medication_profile,
                    "pediatric_assessment": pediatric_assessment,
                    "skip_evaluation": True,
                },
            )
            return {"response": response, "intent": "ask_user"}

        if pediatric_assessment.get("block_recommendation"):
            response = ChatResponse(
                message=(
                    "Tôi tạm thời chưa thể khuyến nghị liều vì có dấu hiệu nguy cơ cao ở trẻ em. "
                    "Bạn nên xác nhận lại với bác sĩ/dược sĩ trước khi dùng."
                ),
                agent_type=AgentType.PEDIATRIC_SAFETY,
                severity=SeverityLevel.LEVEL_4_CONTRAINDICATED,
                confidence=1.0,
                warnings=pediatric_assessment.get("alerts", []),
                metadata={
                    "pediatric_assessment": pediatric_assessment,
                    "medication_profile": medication_profile,
                    "triage_risk": triage_risk,
                    "requires_clarification": True,
                    "skip_evaluation": True,
                },
            )
            return {"response": response, "intent": "ask_user"}

        return {"request": request}

    def route_after_clarification(self, state: AgentState) -> str:
        if state.get("intent") == "ask_user":
            return "ask_user"
        return self._normalize_graph_intent(state.get("intent", "general"))

    async def node_drug_info(self, state: AgentState) -> Dict[str, Any]:
        response = await self.drug_info_agent.process(state["request"])
        return {"response": response}

    async def node_interaction_check(self, state: AgentState) -> Dict[str, Any]:
        response = await self.interaction_agent.process(state["request"])
        return {"response": response}

    async def node_dosage_advisor(self, state: AgentState) -> Dict[str, Any]:
        response = await self.dosage_agent.process(state["request"])
        return {"response": response}

    async def node_general(self, state: AgentState) -> Dict[str, Any]:
        # Nếu đã có response từ node_check_clarification thì giữ nguyên
        if state.get("response"):
            return {}
        response = await self.general_agent.process(state["request"])
        return {"response": response}

    async def node_adversarial_review(self, state: AgentState) -> Dict[str, Any]:
        """Node thẩm định chéo câu trả lời của AI"""
        resp = state["response"]
        if not resp or resp.metadata.get("requires_clarification"):
            return {}

        review_result = await self.critic_agent.review(state["request"], resp)
        
        if not review_result.get("is_valid", True):
            print(f"WARNING: Critic rejected response: {review_result.get('reason')}")
            # Nếu phê bình phát hiện lỗi nặng, đính kèm feedback vào metadata để AI tự học
            resp.metadata["critic_feedback"] = review_result.get("reason")
            # Nếu có đề xuất sửa đổi khẩn cấp, cập nhật vào message với văn phong tinh tế
            if review_result.get("critical_fix"):
                resp.message = f"**Ghi chú chuyên môn:** {review_result.get('critical_fix')}\n\n---\n{resp.message}"
        
        return {"response": resp}

    async def node_safety_guardrail(self, state: AgentState) -> Dict[str, Any]:
        """Node kiểm duyệt an toàn dựa trên luật cứng (Deterministic)"""
        resp = state["response"]
        if not resp:
            return {}

        # Nếu là câu hỏi làm rõ, bỏ qua safety check nội dung (tránh false positive)
        if resp.metadata.get("requires_clarification"):
            return {"response": resp}

        print("LOG: Running structured safety guardrails...")
        user_query = state["request"].message
        request_context = state["request"].context or {}
        # LOG: Tách biệt Input và Output để tránh AI nhắc tên thuốc gây cảnh báo giả
        # Chỉ check hành vi trên Input
        is_behavior_safe, behavior_warnings, behavior_severity = self.safety_engine.check_behavior(user_query)
        
        # Check tương tác thuốc trên Input (Các thuốc người dùng nhắc đến)
        input_drugs = self.safety_engine.scan_text_for_drugs(user_query)
        is_interact_safe, interaction_warnings, interaction_severity = self.safety_engine.check_interaction(input_drugs)
        
        max_severity = max(behavior_severity, interaction_severity, resp.severity)
        resp.severity = max_severity
        
        unique_warnings = list(dict.fromkeys(behavior_warnings + interaction_warnings + resp.warnings))

        med_profile = request_context.get("medication_profile", {})
        ped = request_context.get("pediatric_assessment", {})
        triage = request_context.get("triage_risk", {})

        precheck_warnings = []
        precheck_warnings.extend(med_profile.get("missing_info", []))
        precheck_warnings.extend(ped.get("alerts", []))

        if triage.get("risk_level") == "urgent":
            precheck_warnings.append("Có dấu hiệu cần đi khám trong ngày để đảm bảo an toàn.")
            max_severity = max(max_severity, SeverityLevel.LEVEL_3_MODERATE)

        unique_warnings = list(dict.fromkeys(unique_warnings + precheck_warnings))
        resp.warnings = unique_warnings
        resp.metadata.update(
            {
                "medication_profile": med_profile,
                "pediatric_assessment": ped,
                "triage_risk": triage,
            }
        )
        
        if unique_warnings:
            if max_severity >= SeverityLevel.LEVEL_4_CONTRAINDICATED:
                prefix = "CRITICAL ERROR: NGUY HIỂM." if max_severity == SeverityLevel.LEVEL_5_FATAL else "CẢNH BÁO NGHIÊM TRỌNG."
                resp.message = f"{prefix}\n\n" + "\n".join(unique_warnings) + "\n\nChúng tôi đã chặn phản hồi từ AI để đảm bảo an toàn."
            else:
                # Không chèn tiền tố WARNING khô khan cho các mức độ nhẹ
                # Để người dùng đọc nội dung tư vấn tự nhiên của AI
                # Các cảnh báo nhẹ sẽ được Frontend hiển thị qua box Warning riêng
                pass
            
        return {"response": resp}

    async def node_evaluate(self, state: AgentState) -> Dict[str, Any]:
        resp = state["response"]
        if (
            not settings.ENABLE_RESPONSE_EVALUATION
            or not resp
            or resp.metadata.get("requires_clarification")
            or resp.metadata.get("skip_evaluation")
        ):
            return {"response": resp}

        query = state["request"].message
        print("LOG: Self-evaluating response quality...")
        
        try:
            eval_score = await self.evaluator.evaluate_response(query, resp.message, "Medical Data Context")
            resp.metadata["evaluation"] = eval_score
            
            if eval_score.get('accuracy', 0) >= 0.8 and eval_score.get('empathy', 0) >= 0.8:
                import asyncio
                redacted_query = self.redactor.redact(query)
                redacted_resp = self.redactor.redact(resp.message)
                await asyncio.to_thread(self._log_high_quality_interaction, redacted_query, redacted_resp, eval_score)
        except Exception as e:
            print(f"ERROR: Evaluation failed: {e}")
            
        return {"response": resp}

    def _log_high_quality_interaction(self, query: str, response: str, score: Dict):
        import json
        log_file = Path(settings.ROOT_DIR) / "data" / "master" / "rl_training_data.jsonl"
        data = {"prompt": query, "completion": response, "score": score}
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
        print("SUCCESS: Redacted interaction logged for RL training.")

    async def chat(self, request: ChatRequest) -> ChatResponse:
        initial_state: AgentState = {
            "request": request,
            "intent": "",
            "response": None,
            "history": [],
            "evaluation": None
        }
        final_state = await self.graph.ainvoke(initial_state)
        return final_state["response"]

# Global instance
_orchestrator = None
def get_orchestrator():
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator
