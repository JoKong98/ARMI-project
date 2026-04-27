from __future__ import annotations

DIRECT_MEDICAL_KEYWORDS = (
    "진단",
    "처치",
    "치료",
    "수술",
    "주사",
    "의료기기 조작",
    "상처 봐",
)


def is_direct_medical_request(text: str) -> bool:
    return any(keyword in text for keyword in DIRECT_MEDICAL_KEYWORDS)

