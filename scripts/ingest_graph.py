"""
PHARMACEUTICAL AI ASSISTANT 2.0 - NEO4J DATA INGESTION
Tự động nạp dữ liệu Tương tác thuốc và Chỉ định vào GraphDB (Neo4j).
Chạy file này để khởi tạo dữ liệu mẫu cho GraphRAG.
"""
from neo4j import GraphDatabase
import os
import sys

# Đảm bảo import được backend module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from backend.config import settings

# Dữ liệu mẫu (Thực tế sẽ load từ CSV hoặc API)
sample_data = [
    {
        "name": "Sildenafil",
        "indications": ["Rối loạn cương dương", "Tăng áp động mạch phổi"],
        "interactions": [
            {"target": "Nitroglycerin", "severity": "Fatal", "desc": "Gây tụt huyết áp nghiêm trọng, đe dọa tính mạng."}
        ]
    },
    {
        "name": "Warfarin",
        "indications": ["Huyết khối tĩnh mạch", "Rung nhĩ"],
        "interactions": [
            {"target": "Aspirin", "severity": "High", "desc": "Tăng nguy cơ chảy máu nặng."}
        ]
    },
    {
        "name": "Paracetamol",
        "indications": ["Đau nhẹ", "Sốt"],
        "interactions": []
    }
]

def clear_db(session):
    """Xóa trắng DB hiện tại"""
    session.run("MATCH (n) DETACH DELETE n")
    print("LOG: Neo4j database cleared.")

def create_drug_node(session, drug_data):
    """Tạo Node Thuốc và các Node Chỉ định, Tương tác"""
    drug_name = drug_data["name"]
    
    # Tạo Node Drug
    session.run("MERGE (d:Drug {name: $name})", name=drug_name)
    
    # Tạo Indications
    for ind in drug_data.get("indications", []):
        session.run("""
            MERGE (d:Drug {name: $drug_name})
            MERGE (i:Indication {name: $ind_name})
            MERGE (d)-[:TREATS]->(i)
        """, drug_name=drug_name, ind_name=ind)
        
    # Tạo Interactions
    for inter in drug_data.get("interactions", []):
        target = inter["target"]
        severity = inter["severity"]
        desc = inter["desc"]
        
        session.run("""
            MERGE (d1:Drug {name: $drug_name})
            MERGE (d2:Drug {name: $target_name})
            MERGE (d1)-[r:INTERACTS_WITH {severity: $severity, description: $desc}]->(d2)
            MERGE (d2)-[r2:INTERACTS_WITH {severity: $severity, description: $desc}]->(d1)
        """, drug_name=drug_name, target_name=target, severity=severity, desc=desc)
        
    print(f"SUCCESS: Inserted Graph data for {drug_name}")

import time

def main():
    print(f"LOG: Connecting to Neo4j at {settings.NEO4J_URI}...")
    driver = None
    max_retries = 10
    retry_delay = 5
    
    for i in range(max_retries):
        try:
            driver = GraphDatabase.driver(
                settings.NEO4J_URI, 
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            driver.verify_connectivity()
            print("SUCCESS: Connected to Neo4j!")
            break
        except Exception as e:
            print(f"LOG: Neo4j not ready yet (Attempt {i+1}/{max_retries}). Waiting {retry_delay}s...")
            time.sleep(retry_delay)
            if i == max_retries - 1:
                print(f"CRITICAL: Failed to connect to Neo4j after {max_retries} attempts: {e}")
                return

    with driver.session() as session:
        clear_db(session)
        for drug in sample_data:
            create_drug_node(session, drug)
            
    driver.close()
    print("LOG: Neo4j Graph Ingestion Completed.")

if __name__ == "__main__":
    main()
