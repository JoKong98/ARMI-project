from __future__ import annotations

MEMORY_EXTRACTION_SYSTEM_PROMPT = """You extract long-term memories from patient conversations.

Return only JSON with this exact shape:
{
  "memories": [
    {
      "memoryCategory": "PROFILE or EPISODIC or CORRECTION",
      "memoryType": "see allowed types below",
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

ALLOWED memoryType per memoryCategory (you MUST use exact values):
- PROFILE: preference | dislike | routine | communication | accessibility | care_context
- EPISODIC: life_story | personal_event | family_memory | emotional_memory | conversation_topic
- CORRECTION: correction

When to use each category:
- PROFILE: durable preferences, dislikes, routines, communication style, accessibility needs, care context
- EPISODIC: personal stories, past memories, family events, places, emotions, recurring topics
- CORRECTION: user explicitly corrects or cancels a previously stated fact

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
