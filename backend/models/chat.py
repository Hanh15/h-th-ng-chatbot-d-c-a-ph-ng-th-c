"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DATA MODELS
"""
from typing import List, Dict, Any, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field

class AgentType(str, Enum):
    ORCHESTRATOR = "orchestrator"
    DRUG_INFO = "drug_info"
    DOSAGE_ADVISOR = "dosage_advisor"
    INTERACTION_CHECKER = "interaction_checker"
    MEDICINE_RECONCILIATION = "medication_reconciliation"
    PEDIATRIC_SAFETY = "pediatric_safety"
    TRIAGE_RISK = "triage_risk"
    SAFETY_MONITOR = "safety_monitor"
    GENERAL = "general"

class SeverityLevel(int, Enum):
    LEVEL_1_INFO = 1
    LEVEL_2_CAUTION = 2
    LEVEL_3_MODERATE = 3
    LEVEL_4_CONTRAINDICATED = 4
    LEVEL_5_FATAL = 5

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default_session"
    # LOG: Thêm context để giữ vòng lặp clarification
    context: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    message: str
    agent_type: AgentType
    severity: SeverityLevel = SeverityLevel.LEVEL_1_INFO
    confidence: float = 0.0
    sources: List[str] = []
    warnings: List[str] = []
    suggestions: List[str] = []
    metadata: Dict[str, Any] = {}

# --- LANGGRAPH STATE ---
from typing import TypedDict

class AgentState(TypedDict):
    """Định nghĩa trạng thái di chuyển qua các node trong Graph"""
    request: ChatRequest
    intent: str
    response: Optional[ChatResponse]
    history: List[Dict[str, str]]
    evaluation: Optional[Dict[str, Any]]
