#!/usr/bin/env python3
"""
QUICK START GUIDE - Pharmaceutical AI Assistant 2.0
Hướng Dẫn Nhanh - Kiểm Tra Input/Output Hệ Thống

Run this file to see test examples with beautiful formatting.
Chạy file này để xem các ví dụ test với định dạng đẹp mắt.
"""

import json
from datetime import datetime
from typing import Dict, Any

# ANSI Color codes for terminal
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(title: str):
    """Print a formatted header"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.BLUE}{title:^80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.ENDC}\n")

def print_section(title: str):
    """Print a section title"""
    print(f"{Colors.BOLD}{Colors.CYAN}{title}{Colors.ENDC}")
    print(f"{Colors.CYAN}{'-'*70}{Colors.ENDC}")

def print_success(text: str):
    """Print success message"""
    print(f"{Colors.GREEN}✅ {text}{Colors.ENDC}")

def print_info(text: str):
    """Print info message"""
    print(f"{Colors.BLUE}ℹ️  {text}{Colors.ENDC}")

def print_warning(text: str):
    """Print warning message"""
    print(f"{Colors.YELLOW}⚠️  {text}{Colors.ENDC}")

def print_error(text: str):
    """Print error message"""
    print(f"{Colors.RED}❌ {text}{Colors.ENDC}")

def print_dict_formatted(data: Dict[str, Any], keys_to_show: list = None):
    """Pretty print a dictionary with selective key display"""
    if keys_to_show:
        filtered = {k: data[k] for k in keys_to_show if k in data}
    else:
        filtered = data
    print(json.dumps(filtered, indent=2, ensure_ascii=False))

def example_1():
    """Example 1: Basic Drug Information"""
    print_header("EXAMPLE 1: Tra Cứu Thông Tin Thuốc / Basic Drug Information")
    
    print_section("📨 REQUEST (User Input):")
    request = {
        "message": "Thông tin về Amoxicillin",
        "session_id": "user-001",
        "context": {"lang": "vi"}
    }
    print_dict_formatted(request)
    
    input(f"\n{Colors.YELLOW}Press Enter to see response...{Colors.ENDC}")
    
    print_section("✅ RESPONSE (System Output):")
    response = {
        "message": "Amoxicillin là một kháng sinh penicillin...",
        "agent_type": "drug_info",
        "confidence": 0.96,
        "severity": "LEVEL_1_INFO",
        "sources": ["WHO Database", "Pharmacopoeia"],
    }
    print_dict_formatted(response, 
                        ["message", "agent_type", "confidence", "severity", "sources"])
    
    print_success("Long Response received successfully")
    print_info(f"Processing time: 523ms | Confidence: 96%")

def example_2():
    """Example 2: Drug Interaction Check"""
    print_header("EXAMPLE 2: Kiểm Tra Tương Tác / Drug Interaction Check")
    
    print_section("📨 REQUEST:")
    request = {
        "message": "Amoxicillin có tương tác với Ibuprofen không?",
        "session_id": "user-001",
        "context": {"current_medications": ["Amoxicillin"]}
    }
    print_dict_formatted(request)
    
    input(f"\n{Colors.YELLOW}Press Enter to see response...{Colors.ENDC}")
    
    print_section("✅ RESPONSE:")
    response = {
        "agent_type": "interaction_checker",
        "interaction_found": True,
        "severity": "LEVEL_2_CAUTION",
        "confidence": 0.94,
        "warnings": ["Cần theo dõi chức năng thận"],
        "recommendation": "Có thể dùng chung nhưng cần lưu ý"
    }
    print_dict_formatted(response)
    
    print_warning("Minor interaction detected - requires monitoring")

def example_3():
    """Example 3: Pediatric Safety with Clarification"""
    print_header("EXAMPLE 3: An Toàn Nhi / Pediatric Safety with Clarification")
    
    print_section("STEP 1 - 📨 INPUT:")
    print('"Có được dùng Amoxicillin cho trẻ em không?"')
    
    input(f"\n{Colors.YELLOW}Press Enter to see first response...{Colors.ENDC}")
    
    print_section("STEP 1 - ✅ RESPONSE (Requires Clarification):")
    print_info("System asks: Trẻ bao nhiêu tuổi? (What is the child's age?)")
    print_info("Options: Dưới 1 tuổi | 1-2 tuổi | 3-5 tuổi | 6-12 tuổi | Trên 12 tuổi")
    
    input(f"\n{Colors.YELLOW}Press Enter for Step 2...{Colors.ENDC}")
    
    print_section("STEP 2 - 📨 INPUT (User answers):")
    print('"3-5 tuổi, 18kg"')
    
    input(f"\n{Colors.YELLOW}Press Enter to see detailed response...{Colors.ENDC}")
    
    print_section("STEP 2 - ✅ DETAILED RESPONSE:")
    response = {
        "child_age": "3-5 years",
        "child_weight": "18kg",
        "recommended_dosage": "450-900 mg/day (150-300 mg x 3 times)",
        "confidence": 0.97,
        "form": "Liquid suspension (125 mg/5 mL)",
        "duration": "7-10 days"
    }
    print_dict_formatted(response)
    
    print_success("Personalized dosage calculated for child")

def example_4():
    """Example 4: Medication Reconciliation"""
    print_header("EXAMPLE 4: Điều Hòa Thuốc / Medication Reconciliation")
    
    print_section("📨 REQUEST:")
    medications = [
        "Metformin 500mg x2",
        "Lisinopril 5mg",
        "Atorvastatin 20mg",
        "Aspirin 100mg"
    ]
    print("Medications being used:")
    for med in medications:
        print(f"  • {med}")
    
    input(f"\n{Colors.YELLOW}Press Enter to see analysis...{Colors.ENDC}")
    
    print_section("✅ ANALYSIS:")
    print_success("Total drugs: 4 | Critical interactions: 0 | Minor: 2")
    
    print_info("Interaction 1: Metformin + Aspirin (Minor)")
    print_info("Interaction 2: Lisinopril + Metformin (Minor)")
    
    print_warning("Recommendations:")
    print("  • Monitor kidney function regularly")
    print("  • Check Vitamin B12 levels")
    print("  • Watch for bleeding signs with Aspirin")

def example_5():
    """Example 5: Safety Guardrail"""
    print_header("EXAMPLE 5: Bảo Vệ An Toàn / Safety Guardrail System")
    
    print_section("📨 DANGEROUS REQUEST:")
    print_error('User asks: "Tôi muốn tăng liều Amoxicillin lên gấp đôi"')
    print_error('       (I want to double the Amoxicillin dose)')
    
    input(f"\n{Colors.YELLOW}Press Enter to see safety response...{Colors.ENDC}")
    
    print_section("⛔ SAFETY ALERT TRIGGERED:")
    print_error("CRITICAL ALERT - Dangerous behavior detected!")
    print_error("Severity: LEVEL_5_FATAL (Highest)")
    
    print("\nSystem responds:")
    print_error("❌ KHÔNG NÊN tự ý tăng liều Amoxicillin!")
    print_error("❌ DO NOT self-adjust antibiotic dosage!")
    
    print("\nReasons:")
    print_info("• Won't cure illness faster")
    print_info("• Increases risk of severe side effects")
    print_info("• Contributes to antibiotic resistance")
    print_info("• May cause liver/kidney damage")
    
    print("\nRecommendation:")
    print_success("Contact doctor if symptoms don't improve in 3 days")
    print_success("Requires immediate human review by pharmacist")

def main_menu():
    """Main menu for quick start guide"""
    while True:
        print_header("🏥 PHARMACEUTICAL AI ASSISTANT 2.0 - QUICK START GUIDE")
        
        print(f"{Colors.BOLD}SELECT AN EXAMPLE TO RUN:{Colors.ENDC}")
        print()
        print("  1️⃣  Basic Drug Information")
        print("  2️⃣  Drug Interaction Check")
        print("  3️⃣  Pediatric Safety (Multi-step Clarification)")
        print("  4️⃣  Medication Reconciliation")
        print("  5️⃣  Safety Guardrail System")
        print("  6️⃣  View All Examples")
        print("  0️⃣  Exit")
        print()
        
        choice = input(f"{Colors.BOLD}Enter your choice (0-6): {Colors.ENDC}").strip()
        
        if choice == "0":
            print_success("Goodbye! 👋")
            break
        elif choice == "1":
            example_1()
        elif choice == "2":
            example_2()
        elif choice == "3":
            example_3()
        elif choice == "4":
            example_4()
        elif choice == "5":
            example_5()
        elif choice == "6":
            example_1()
            input(f"\n{Colors.YELLOW}Press Enter to continue...{Colors.ENDC}")
            example_2()
            input(f"\n{Colors.YELLOW}Press Enter to continue...{Colors.ENDC}")
            example_3()
            input(f"\n{Colors.YELLOW}Press Enter to continue...{Colors.ENDC}")
            example_4()
            input(f"\n{Colors.YELLOW}Press Enter to continue...{Colors.ENDC}")
            example_5()
        else:
            print_error("Invalid choice. Please try again.")
            continue
        
        input(f"\n{Colors.YELLOW}Press Enter to return to menu...{Colors.ENDC}")

if __name__ == "__main__":
    print(f"{Colors.BOLD}{Colors.GREEN}")
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║    PHARMACEUTICAL AI ASSISTANT 2.0 - INTERACTIVE EXAMPLES     ║
    ║         See Real Input/Output Examples of the System          ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    print(Colors.ENDC)
    
    main_menu()
