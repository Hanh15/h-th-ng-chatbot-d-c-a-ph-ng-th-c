"""
PHARMACEUTICAL AI ASSISTANT 2.0 - FASTAPI ENTRY POINT
"""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from backend.models.chat import ChatRequest, ChatResponse
from backend.agents.orchestrator import Orchestrator, get_orchestrator
from backend.config import settings

_warmup_ready = False
_warmup_error = ""


async def _warmup_runtime() -> None:
    """Khởi tạo các thành phần nặng ở nền để giảm độ trễ request đầu tiên."""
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
    # Khởi tạo nhẹ + warmup nền để tránh request đầu tiên bị chậm.
    warmup_task = asyncio.create_task(_warmup_runtime())
    yield
    warmup_task.cancel()
    print(f"LOG: Shutting down {settings.APP_NAME}...")

app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

# LOG: Khôi phục cấu hình CORS an toàn cho Production
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest, 
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    try:
        response = await orchestrator.chat(request)
        return response
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"ERROR: API Error: {e}")
        raise HTTPException(status_code=500, detail="Internal Server Error")

@app.get("/api/health")
def health_check():
    if not _warmup_ready:
        raise HTTPException(status_code=503, detail={"status": "warming", "version": "2.0"})
    return {"status": "healthy", "version": "2.0", "warmup_error": _warmup_error or None}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
