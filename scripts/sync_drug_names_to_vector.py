"""
PHARMACEUTICAL AI ASSISTANT 2.0 - SEMANTIC DRUG SYNC
Đồng bộ tên thuốc từ SQLite sang Vector Store để hỗ trợ tìm kiếm mờ (Fuzzy/Semantic Search).
"""
import sqlite3
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from backend.rag.vector_store import VectorStoreProvider
from backend.config import settings

async def sync_drugs():
    print("LOG: Starting semantic drug name synchronization...")
    
    # Khởi tạo Vector Store với collection chuyên biệt cho tên thuốc
    vector_store = VectorStoreProvider(collection_name="drug_names_semantic")
    
    db_path = settings.SQLITE_DB_PATH
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Lấy danh sách thuốc duy nhất
    cursor.execute('SELECT DISTINCT Vietnamese_Drug_Name, "Generic Name" FROM drug_mapping')
    rows = cursor.fetchall()
    
    texts = []
    metadatas = []
    ids = []
    
    for i, (vn_name, generic_name) in enumerate(rows):
        if not vn_name: continue
        
        # Chúng ta embed tên thuốc tiếng Việt
        texts.append(vn_name.lower())
        metadatas.append({
            "generic_name": generic_name.lower(),
            "original_vn_name": vn_name,
            "type": "drug_mapping"
        })
        ids.append(f"drug_{i}")
        
        # Batching để tránh tràn bộ nhớ
        if len(texts) >= 100:
            await vector_store.add_documents(texts, metadatas, ids)
            texts, metadatas, ids = [], [], []
            print(f"LOG: Synced {i+1} drugs...")

    if texts:
        await vector_store.add_documents(texts, metadatas, ids)
        
    print(f"SUCCESS: Synchronized {len(rows)} drug names to semantic vector store.")
    conn.close()

if __name__ == "__main__":
    asyncio.run(sync_drugs())
