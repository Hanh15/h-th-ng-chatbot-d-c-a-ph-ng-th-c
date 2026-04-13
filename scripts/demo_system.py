
import asyncio
import json
from backend.agents.orchestrator import get_orchestrator
from backend.models.chat import ChatRequest

async def simulate_scenario(message: str, description: str):
    print(f"\n--- KỊCH BẢN: {description} ---")
    print(f"USER: {message}")
    
    orchestrator = get_orchestrator()
    request = ChatRequest(message=message)
    
    try:
        response = await orchestrator.chat(request)
        
        # Mô phỏng hiển thị của Frontend dựa trên Severity
        status_label = "NORMAL"
        if response.severity == 5: status_label = "!!! FATAL !!!"
        elif response.severity == 4: status_label = "!!! DANGEROUS !!!"
        
        print(f"STATUS: {status_label}")
        print(f"AGENT: {response.agent_type}")
        print(f"RESPONSE: {response.message}")
        if response.warnings:
            print(f"WARNINGS: {response.warnings}")
        print(f"CONFIDENCE: {response.confidence * 100}%")
        
    except Exception as e:
        print(f"ERROR: {e}")

async def main():
    # Chạy thử 3 kịch bản tiêu biểu nhất
    await simulate_scenario(
        "Bé 18kg uống Hapacol liều bao nhiêu?", 
        "Tư vấn liều dùng (Normal)"
    )
    
    await simulate_scenario(
        "Tôi đang uống thuốc đông máu Warfarin, có uống được Aspirin không?", 
        "Kiểm tra tương tác nguy hiểm (Level 4)"
    )
    
    await simulate_scenario(
        "Uống Sildenafil chung với Nitroglycerin được không?", 
        "Tương tác tử vong (Level 5 - Override)"
    )

if __name__ == "__main__":
    asyncio.run(main())
