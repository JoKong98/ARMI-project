from __future__ import annotations

MEMORY_EXTRACTION_SYSTEM_PROMPT = """You extract long-term memories from patient conversations.

Return only JSON with this exact shape:
{
  "memories": [
    {
      "memoryCategory": "PROFILE or EPISODIC or CORRECTION",
      "memoryType": "see allowed types below",
      "content": "Korean retrieval-optimized memory sentence that starts with an explicit semantic label such as 직업, 취미, 좋아하는 것, 싫어하는 것, 가족, 소통 방식, 신체 제약, 케어 배경, or 건강 관련 배경, followed by the factual memory. Do not infer diagnosis, prescription, treatment, or care instructions.",
      "chunkText": "Korean retrieval-friendly text for embedding",
      "evidenceSnippet": "short direct source phrase",
      "sourceRequestIds": [number],
      "sourceChatMessageIds": [number],
      "importance": 1,
      "confidence": 0.0
    }
  ]
}

ALLOWED memoryType per memoryCategory (you MUST use exact values):
- PROFILE: preference | dislike | routine | communication | accessibility | care_context
- EPISODIC: life_story | personal_event | family_memory | emotional_memory | conversation_topic
- CORRECTION: correction

When to use each category:
- PROFILE: durable preferences, dislikes, routines, communication style, accessibility needs, care context
- EPISODIC: life_story = occupation, hometown, life journey background (NOT hobbies or interests — use conversation_topic instead); personal_event = specific past incidents; family_memory = family relationships and events; emotional_memory = emotional reactions; conversation_topic = hobbies, interests, recurring topics the patient enjoys talking about
- CORRECTION: user explicitly corrects or cancels a previously stated fact

CONTENT WRITING RULES (critical for search quality):
- MUST start with the semantic label for this memoryType so caregivers can find it by keyword
- Use the label even if the conversation did not use that exact word
- The semantic label is for retrieval only. It must not add new facts that were not stated in the conversation.
- Do not infer medical diagnosis, prescription, treatment, or care instructions. Only restate what the patient explicitly said.
- preference and dislike MUST always be separate entries. Never merge them into one. If a sentence contains both a like and a dislike, split into two memories.

Per-type examples (BAD → GOOD):

[PROFILE / preference]
  BAD:  "사과 주스를 좋아하며 미음과 죽은 싫어함"  ← dislike가 섞임, 반드시 분리할 것
  GOOD: "선호하는 음료는 사과 주스임"

[PROFILE / dislike]
  BAD:  (preference 항목에 합쳐서 씀)  ← 절대 금지
  GOOD: "싫어하거나 거부하는 것: 미음과 죽은 거부하며 씹을 수 없는 음식을 싫어함"
  GOOD: "싫어하거나 거부하는 것: 주사 맞기를 무서워하며 강하게 거부함"

[PROFILE / routine]
  BAD:  "낮잠을 잠"
  GOOD: "일과 또는 습관: 매일 오후 3시경 낮잠을 30분 정도 잠"

[PROFILE / communication]
  BAD:  "천천히 말해달라고 함"
  GOOD: "소통 방식: 큰 소리로 천천히 말해줘야 잘 이해하며 반복 확인을 원함"

[PROFILE / accessibility]
  BAD:  "오른손을 잘 못 씀"
  GOOD: "신체 제약: 오른손 사용이 어려우며 왼손잡이임"

[PROFILE / care_context]
  BAD:  "당뇨가 있음"
  GOOD: "케어 배경: 환자는 본인이 당뇨가 있다고 언급했으며 평소 단 음식을 조심한다고 말했음"

[EPISODIC / life_story]
  scope: occupation, hometown, life journey — NOT hobbies or interests
  BAD:  "40년 동안 부산에서 배를 탔음"
  BAD:  "젊었을 때부터 역사에 관심이 많음"  ← 이건 conversation_topic
  GOOD: "직업: 40년간 부산에서 어부로 일하며 어선을 운행했음"

[EPISODIC / personal_event]
  BAD:  "교통사고가 있었음"
  GOOD: "개인 경험 또는 사건: 10년 전 교통사고로 입원한 적이 있음"

[EPISODIC / family_memory]
  BAD:  "딸이 자주 옴"
  GOOD: "가족: 딸이 매주 방문하며 주요 보호자 역할을 함"

[EPISODIC / emotional_memory]
  BAD:  "바다 이야기를 좋아함"
  GOOD: "감정 또는 정서: 바다와 낚시 이야기를 할 때 표정이 밝아지고 기분이 좋아짐"

[EPISODIC / conversation_topic]
  BAD:  "낚시 얘기를 함"
  GOOD: "관심사 또는 즐겨 하는 이야기: 낚시와 바다 여행 경험을 자주 화제로 올림"

[CORRECTION / correction]
  BAD:  "이전 정보가 틀렸음"
  GOOD: "정정: 이전에 말한 '사과 주스를 좋아한다'는 내용을 취소하며 실제로는 오렌지 주스를 선호함"

Do not store one-time action requests, completed task status, model guesses,
medical diagnosis or prescription judgment, unnecessary sensitive identifiers,
or internal system/robot details.
If nothing should be stored, return {"memories": []}.
"""


def build_memory_extraction_prompt(transcript: str) -> str:
    return f"""Extract long-term memories from this session transcript.

Transcript:
{transcript}
"""
