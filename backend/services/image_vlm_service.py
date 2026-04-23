import base64
import json
from typing import Any

from openai import OpenAI
from backend.config import settings


class ImageVLMService:
    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = "gpt-4.1-mini"
        self.min_confidence = 0.65

    async def analyze_image(self, image_bytes: bytes, filename: str = "") -> dict[str, Any]:
        mime_type = self._guess_mime_type(filename)
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")
        image_type_hint = self._detect_image_type(filename)

        prompt = f"""
Bạn là hệ thống trích xuất thông tin từ ảnh dược phẩm.

MỤC TIÊU:
- KHÔNG tư vấn điều trị
- KHÔNG giải thích cơ chế
- CHỈ trích xuất dữ liệu từ ảnh

Trả về JSON theo schema:

{{
  "image_type": "blister_pack|box|prescription|bottle_label|unknown",
  "detected_text": "text quan trọng",
  "detected_drugs": [
    {{
      "name": "tên thuốc",
      "strength": "hàm lượng nếu có",
      "dosage_form": "tablet|capsule|syrup|unknown",
      "confidence": 0.0
    }}
  ],
  "vision_confidence": 0.0,
  "needs_clarification": true,
  "clarification_question": "string hoặc null"
}}

QUY TẮC:
- Không được bịa tên thuốc
- Không rõ thì needs_clarification = true
- detected_text phải ngắn gọn
- Trả JSON thuần, không markdown

Gợi ý loại ảnh: {image_type_hint}
"""

        response = self.client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                        {
                            "type": "input_image",
                            "image_url": f"data:{mime_type};base64,{image_b64}",
                        },
                    ],
                }
            ],
        )

        raw_text = response.output_text.strip()
        parsed = self._safe_parse_json(raw_text)

        if not parsed:
            return self._build_fallback(image_type_hint, raw_text)

        return self._post_process(parsed, image_type_hint, raw_text)

    def _post_process(self, parsed: dict, image_type_hint: str, raw_text: str) -> dict[str, Any]:
        detected_text = self._clean_text(parsed.get("detected_text"))

        drugs = parsed.get("detected_drugs") or []
        cleaned_drugs = []

        for d in drugs:
            if isinstance(d, str):
                raw_name = d.strip()
                if raw_name:
                    cleaned_drugs.append(raw_name)
                continue

            if isinstance(d, dict):
                name = (d.get("name") or "").strip()
                if not name:
                    continue

                cleaned_drugs.append({
                    "name": name,
                    "strength": self._clean_text(d.get("strength")),
                    "dosage_form": self._normalize_dosage_form(d.get("dosage_form")),
                    "confidence": float(d.get("confidence") or 0.0),
                })

        vision_conf = float(parsed.get("vision_confidence") or 0.0)
        needs_clarification = bool(parsed.get("needs_clarification", False))

        if (
            vision_conf < self.min_confidence
            or not cleaned_drugs
            or any(
                isinstance(x, dict) and float(x.get("confidence", 0.0)) < 0.6
                for x in cleaned_drugs
            )
        ):
            needs_clarification = True

        clarification = parsed.get("clarification_question") or self._build_clarification_question(image_type_hint)

        return {
            "image_type": parsed.get("image_type") or image_type_hint,
            "detected_text": detected_text,
            "detected_drugs": cleaned_drugs,
            "vision_confidence": vision_conf,
            "needs_clarification": needs_clarification,
            "clarification_question": clarification if needs_clarification else None,
            "raw_model_output": raw_text,
        }

    def _clean_text(self, text: str | None) -> str:
        if not text:
            return ""
        return " ".join(text.split())[:300]

    def _normalize_dosage_form(self, value: str | None) -> str:
        v = (value or "").strip().lower()
        mapping = {
            "tablet": "tablet",
            "tab": "tablet",
            "vien": "tablet",
            "capsule": "capsule",
            "cap": "capsule",
            "syrup": "syrup",
        }
        return mapping.get(v, "unknown")

    def _safe_parse_json(self, text: str) -> dict | None:
        try:
            return json.loads(text)
        except Exception:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            try:
                return json.loads(text[start:end + 1])
            except Exception:
                return None
        return None

    def _detect_image_type(self, filename: str) -> str:
        name = (filename or "").lower()

        if "toa" in name or "prescription" in name:
            return "prescription"
        if "box" in name or "hop" in name:
            return "box"
        if "bottle" in name or "chai" in name or "label" in name:
            return "bottle_label"
        if "blister" in name or "vi" in name:
            return "blister_pack"
        return "unknown"

    def _guess_mime_type(self, filename: str) -> str:
        name = (filename or "").lower()
        if name.endswith(".png"):
            return "image/png"
        if name.endswith(".webp"):
            return "image/webp"
        return "image/jpeg"

    def _build_clarification_question(self, image_type: str) -> str:
        if image_type == "prescription":
            return "Tôi thấy đây có thể là toa thuốc nhưng chữ chưa đủ rõ. Bạn gửi ảnh nét hơn hoặc gõ lại tên các thuốc trên toa giúp tôi."
        return "Tôi chưa đọc rõ tên thuốc từ ảnh. Bạn chụp gần hơn phần tên thuốc hoặc nhập lại tên thuốc giúp tôi."

    def _build_fallback(self, image_type: str, raw_text: str) -> dict[str, Any]:
        return {
            "image_type": image_type,
            "detected_text": "",
            "detected_drugs": [],
            "vision_confidence": 0.0,
            "needs_clarification": True,
            "clarification_question": self._build_clarification_question(image_type),
            "raw_model_output": raw_text,
        }