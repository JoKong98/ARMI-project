from __future__ import annotations

MEMORY_EXTRACTION_SYSTEM_PROMPT = """You extract long-term memories from patient conversations.

Return only JSON with this exact shape:
{
  "memories": [
    {
      "memoryCategory": "PROFILE | EPISODIC | CORRECTION",
      "memoryType": "preference | dislike | routine | communication | accessibility | care_context | life_story | personal_event | family_memory | emotional_memory | conversation_topic | correction",
      "content": "Korean concise memory sentence",
      "chunkText": "Korean retrieval-friendly text for embedding",
      "evidenceSnippet": "short direct source phrase",
      "sourceRequestIds": [number],
      "sourceChatMessageIds": [number],
      "importance": 1,
      "confidence": 0.0
    }
  ]
}

Store PROFILE when the information is a durable preference, dislike, routine,
communication style, accessibility need, or care context.
Store EPISODIC when the user shares a personal story, memory, family event, place,
emotion, or recurring conversation topic.
Store CORRECTION when the user explicitly updates or cancels a previous memory.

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
