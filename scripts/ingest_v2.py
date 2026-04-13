"""
PHARMACEUTICAL AI ASSISTANT 2.0 - DATA INGESTION SCRIPT
Quy trình nạp dữ liệu Dược điển Việt Nam chuẩn hóa.
"""
import os
import json
import sys
import asyncio
from pathlib import Path

# Thêm PROJECT_ROOT vào sys.path để import backend
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from langchain_text_splitters import RecursiveCharacterTextSplitter
from backend.rag.vector_store import get_vector_store
from backend.config import settings
from loguru import logger

# --- CẤU HÌNH ---
DATA_FILE = PROJECT_ROOT / "data" / "data json" / "duoc_thu_data.json"

class IngestionPipeline:
    def __init__(self):
        self.vector_store = get_vector_store()
        # Sử dụng splitter với các dấu ngắt câu phổ biến trong tiếng Việt
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800, # Nhỏ hơn một chút để tăng độ tập trung ngữ nghĩa
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", ", ", " ", ""]
        )

    def sanitize_content(self, text: str) -> str:
        """Làm sạch văn bản khỏi các thông tin rác"""
        if not text: return ""
        lines = text.split('\n')
        cleaned = []
        garbage_keywords = ["[ẢNH CẦN OCR", "Thêm vào giỏ", "Mua ngay", "Liên hệ", "₫"]
        
        for line in lines:
            line = line.strip()
            if not line: continue
            if any(kw in line for kw in garbage_keywords):
                continue
            cleaned.append(line)
        return "\n".join(cleaned)

    async def run(self):
        logger.info(f"LOG: Bắt đầu quy trình nạp dữ liệu từ {DATA_FILE}")
        
        if not DATA_FILE.exists():
            logger.error(f"CRITICAL: Không tìm thấy tệp dữ liệu tại {DATA_FILE}")
            return

        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
        
        logger.info(f"LOG: Đã tải {len(raw_data)} bản ghi thuốc từ JSON")
        
        all_texts = []
        all_metadatas = []
        
        for item in raw_data:
            title = item.get('title', 'Unknown')
            sections = item.get('sections', {})
            url = item.get('url', '')
            
            for section_name, content in sections.items():
                clean_text = self.sanitize_content(content)
                if len(clean_text) < 20: continue # Bỏ qua các mục quá ngắn
                
                # Chia nhỏ văn bản
                chunks = self.text_splitter.split_text(clean_text)
                for chunk in chunks:
                    # Gắn prefix vào nội dung để Vector Store dễ tìm kiếm theo ngữ cảnh
                    enhanced_content = f"Thuốc: {title}\nMục: {section_name}\nNội dung: {chunk}"
                    
                    all_texts.append(enhanced_content)
                    all_metadatas.append({
                        "drug_name": title,
                        "generic_name": title.lower(),
                        "section": section_name,
                        "source": "Dược điển Việt Nam",
                        "url": url
                    })

        total_chunks = len(all_texts)
        logger.info(f"LOG: Tổng cộng {total_chunks} chunks cần nạp")
        
        # Nạp theo lô (Batching)
        batch_size = 500
        for i in range(0, total_chunks, batch_size):
            batch_texts = all_texts[i : i + batch_size]
            batch_metas = all_metadatas[i : i + batch_size]
            
            await self.vector_store.add_documents(batch_texts, batch_metas)
            logger.info(f"PROGRESS: Đã nạp {min(i + batch_size, total_chunks)}/{total_chunks} tài liệu")

        logger.info("SUCCESS: Hoàn tất nạp dữ liệu vào Hệ thống 2.0!")

if __name__ == "__main__":
    pipeline = IngestionPipeline()
    asyncio.run(pipeline.run())
