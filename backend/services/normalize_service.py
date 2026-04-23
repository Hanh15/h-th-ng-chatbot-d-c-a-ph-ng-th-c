"""
NORMALIZE SERVICE - PRODUCTION VERSION

- Chuẩn hóa tên thuốc từ vision
- Map synonym (paracetamol ↔ acetaminophen)
- Clean text để RAG retrieve tốt hơn
"""

import re


class NormalizeService:
    def __init__(self) -> None:
        self.mapping = {
            # 👉 Paracetamol
            "paracetamol": "paracetamol (acetaminophen)",
            "acetaminophen": "paracetamol (acetaminophen)",
            "tylenol": "paracetamol (acetaminophen)",
            "panadol": "paracetamol (acetaminophen)",

            # 👉 NSAIDs
            "ibuprofen": "ibuprofen",
            "advil": "ibuprofen",
            "nurofen": "ibuprofen",

            # 👉 Antibiotics
            "amoxicillin": "amoxicillin",

            # 👉 Allergy
            "cetirizine": "cetirizine",
            "loratadine": "loratadine",

            # 👉 GI
            "omeprazole": "omeprazole",
        }

    def normalize_drug_name(self, name: str) -> str:
        if not name:
            return ""

        value = self._clean(name)

        # 🔥 match exact
        if value in self.mapping:
            return self.mapping[value]

        # 🔥 fuzzy match đơn giản
        for key in self.mapping:
            if key in value:
                return self.mapping[key]

        return value

    # =========================
    # CLEAN TEXT
    # =========================
    def _clean(self, text: str) -> str:
        text = text.lower().strip()

        # remove ký tự đặc biệt
        text = re.sub(r"[^a-z0-9\s]", " ", text)

        # remove double spaces
        text = re.sub(r"\s+", " ", text)

        return text.strip()