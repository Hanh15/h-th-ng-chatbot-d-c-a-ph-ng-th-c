"""
PHARMACEUTICAL AI ASSISTANT 2.0 - ASYNC WORKER
Celery background worker cho các tác vụ nặng (như xử lý OCR, Data Ingestion).
"""
import time
from celery import Celery
from backend.config import settings

# Khởi tạo Celery App
celery_app = Celery(
    "pharma_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Ho_Chi_Minh',
    enable_utc=True,
)

@celery_app.task(name="tasks.process_heavy_ocr")
def process_heavy_ocr(file_path: str):
    """Giả lập tác vụ xử lý OCR bằng VLM trên background"""
    print(f"LOG: [Celery] Bắt đầu xử lý OCR cho file: {file_path}")
    # Chạy các thư viện nặng ở đây để không chặn FastAPI
    time.sleep(5) 
    print(f"SUCCESS: [Celery] Hoàn thành OCR cho file: {file_path}")
    return {"status": "success", "file": file_path, "extracted_text": "Văn bản mẫu được OCR..."}

@celery_app.task(name="tasks.sync_data_to_neo4j")
def sync_data_to_neo4j(drug_data: dict):
    """Giả lập tác vụ đồng bộ dữ liệu vào Neo4j"""
    print(f"LOG: [Celery] Bắt đầu đồng bộ Dữ liệu Thuốc vào Neo4j...")
    time.sleep(2)
    print(f"SUCCESS: [Celery] Đã cập nhật Neo4j cho thuốc {drug_data.get('name')}")
    return {"status": "success"}
