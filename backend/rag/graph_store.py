"""
PHARMACEUTICAL AI ASSISTANT 2.0 - GRAPH STORE
Tích hợp cơ sở dữ liệu đồ thị Neo4j cho GraphRAG (Multi-hop reasoning).
"""
from neo4j import GraphDatabase
from backend.config import settings
from typing import List, Dict, Any

class GraphStore:
    def __init__(self):
        self.uri = settings.NEO4J_URI
        self.user = settings.NEO4J_USER
        self.password = settings.NEO4J_PASSWORD
        self.driver = None
        self._connect()

    def _connect(self):
        try:
            self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            # Verify connection
            self.driver.verify_connectivity()
            print("LOG: Neo4j Graph Database connected successfully.")
        except Exception as e:
            print(f"WARNING: Failed to connect to Neo4j: {e}")
            self.driver = None

    def close(self):
        if self.driver:
            self.driver.close()

    def get_drug_interactions(self, drug_name: str) -> List[Dict[str, str]]:
        """Truy xuất các tương tác thuốc từ Graph Database"""
        if not self.driver:
            return []
            
        query = (
            "MATCH (d:Drug)-[r:INTERACTS_WITH]->(d2:Drug) "
            "WHERE toLower(d.name) = toLower($drug_name) "
            "RETURN d2.name AS target_drug, r.description AS interaction_desc, r.severity AS severity"
        )
        
        results = []
        try:
            with self.driver.session() as session:
                records = session.run(query, drug_name=drug_name)
                for record in records:
                    results.append({
                        "target_drug": record["target_drug"],
                        "interaction_desc": record["interaction_desc"],
                        "severity": record["severity"]
                    })
        except Exception as e:
            print(f"ERROR: Neo4j Query Failed: {e}")
            
        return results

    def get_drug_indications(self, drug_name: str) -> List[str]:
        """Truy xuất các chỉ định của thuốc từ Graph Database"""
        if not self.driver:
            return []
            
        query = (
            "MATCH (d:Drug)-[:TREATS]->(i:Indication) "
            "WHERE toLower(d.name) = toLower($drug_name) "
            "RETURN i.name AS indication"
        )
        
        results = []
        try:
            with self.driver.session() as session:
                records = session.run(query, drug_name=drug_name)
                for record in records:
                    results.append(record["indication"])
        except Exception as e:
            print(f"ERROR: Neo4j Query Failed: {e}")
            
        return results

# Global instance
_graph_store = None
def get_graph_store() -> GraphStore:
    global _graph_store
    if _graph_store is None:
        _graph_store = GraphStore()
    return _graph_store
