"""
PHARMACEUTICAL AI ASSISTANT 2.0 - FASTAPI ENTRY POINT
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware

from backend.models.chat import ChatRequest, ChatResponse
from backend.agents.orchestrator import Orchestrator, get_orchestrator
from backend.config import settings
from backend.services.image_vlm_service import ImageVLMService
from backend.services.mapping_service import get_mapping_service

# =========================================================
# GLOBAL SERVICES
# =========================================================
image_service = ImageVLMService()
normalize_service = get_mapping_service()

_warmup_ready = False
_warmup_error = ""


# =========================================================
# WARMUP
# =========================================================
async def _warmup_runtime() -> None:
    global _warmup_ready, _warmup_error
    try:
        await asyncio.to_thread(get_orchestrator)
        print("LOG: Background warmup completed.")
    except Exception as e:
        _warmup_error = str(e)
        print(f"WARNING: Background warmup failed: {e}")
    finally:
        _warmup_ready = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"LOG: Starting {settings.APP_NAME}...")
    warmup_task = asyncio.create_task(_warmup_runtime())
    yield
    warmup_task.cancel()
    print(f"LOG: Shutting down {settings.APP_NAME}...")


# =========================================================
# APP INIT
# =========================================================
app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# TEXT CHAT
# =========================================================
@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    try:
        return await orchestrator.chat(request)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# IMAGE CHAT
# =========================================================
@app.post("/api/image-chat")
async def image_chat_endpoint(
    file: UploadFile = File(...),
    user_message: str = Form(""),
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    try:
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="File phải là ảnh.")

        image_bytes = await file.read()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Ảnh rỗng.")

        image_result = await image_service.analyze_image(
            image_bytes=image_bytes,
            filename=file.filename or ""
        )

        if image_result.get("needs_clarification", False):
            return {
                "status": "needs_clarification",
                "message": image_result.get("clarification_question")
                or "Tôi chưa đọc rõ ảnh này. Bạn gửi ảnh rõ hơn hoặc nhập tên thuốc giúp tôi.",
                "clarification_question": image_result.get("clarification_question"),
                "image_analysis": image_result,
            }

        detected_drugs = image_result.get("detected_drugs", [])
        detected_text = image_result.get("detected_text", "")

        normalized_drugs = []

        for item in detected_drugs:
            if isinstance(item, str):
                raw_name = item.strip()
                if not raw_name:
                    continue

                normalized_drugs.append({
                    "raw_name": raw_name,
                    "normalized_name": normalize_service.normalize_drug_name(raw_name),
                    "strength": "",
                    "dosage_form": "unknown",
                    "confidence": 0.8,
                })
                continue

            if isinstance(item, dict):
                raw_name = (item.get("name") or "").strip()
                if not raw_name:
                    continue

                normalized_drugs.append({
                    "raw_name": raw_name,
                    "normalized_name": normalize_service.normalize_drug_name(raw_name),
                    "strength": (item.get("strength") or "").strip(),
                    "dosage_form": (item.get("dosage_form") or "unknown").strip(),
                    "confidence": float(item.get("confidence") or 0.0),
                })

        if normalized_drugs:
            drug_lines = []

            for d in normalized_drugs:
                line = d["normalized_name"]

                if d["strength"]:
                    line += f" {d['strength']}"

                if d["dosage_form"] and d["dosage_form"] != "unknown":
                    line += f" ({d['dosage_form']})"

                drug_lines.append(line)

            drug_text = ", ".join(drug_lines)

            base_prompt = (
                f"Tôi gửi ảnh thuốc. Thuốc nhận diện được: {drug_text}. "
                f"Hãy cung cấp công dụng, liều dùng cơ bản, tác dụng phụ, "
                f"chống chỉ định và cảnh báo an toàn."
            )
        else:
            base_prompt = (
                f"Tôi gửi ảnh thuốc hoặc toa thuốc. Nội dung đọc được là: {detected_text}. "
                f"Hãy phân tích thuốc, công dụng, liều dùng, cảnh báo an toàn "
                f"và các điểm cần lưu ý."
            )

        format_instruction = """
Hãy trả lời theo đúng format sau:

1. Có dùng được không:
- Trả lời rõ ràng: Có / Không / Cần thận trọng

2. Liều dùng:
- Ngắn gọn, bullet point

3. Cảnh báo:
- Các nguy cơ quan trọng cần chú ý

4. Khi cần đi khám:
- Những dấu hiệu cần gặp bác sĩ

Yêu cầu:
- Ngắn gọn, rõ ràng, dễ hiểu
- Không lan man
- Không giải thích cơ chế nếu không cần
- Ưu tiên thông tin thực tế cho người dùng
"""

        final_prompt = base_prompt
        if user_message and user_message.strip():
            final_prompt += f"\n\nCâu hỏi người dùng: {user_message.strip()}"

        final_prompt += f"\n\n{format_instruction}"

        synthetic_request = ChatRequest(message=final_prompt)
        response = await orchestrator.chat(synthetic_request)

        result = response.model_dump()
        result["status"] = "answered"
        result["image_analysis"] = {
            "filename": file.filename,
            "image_type": image_result.get("image_type"),
            "vision_confidence": image_result.get("vision_confidence"),
            "detected_text": image_result.get("detected_text"),
            "detected_drugs": normalized_drugs,
        }

        return result

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("ERROR IMAGE:", e)
        raise HTTPException(status_code=500, detail="Internal Server Error")


# =========================================================
# HEALTH CHECK
# =========================================================
@app.get("/api/health")
def health_check():
    if not _warmup_ready:
        raise HTTPException(
            status_code=503,
            detail={"status": "warming", "version": "2.0"}
        )

    return {
        "status": "healthy",
        "version": "2.0",
        "warmup_error": _warmup_error or None
    }


# =========================================================
# RUN LOCAL
# =========================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)