from __future__ import annotations

from enum import StrEnum


class MemoryCategory(StrEnum):
    PROFILE = "PROFILE"
    EPISODIC = "EPISODIC"
    CORRECTION = "CORRECTION"


class ProfileMemoryType(StrEnum):
    PREFERENCE = "preference"
    DISLIKE = "dislike"
    ROUTINE = "routine"
    COMMUNICATION = "communication"
    ACCESSIBILITY = "accessibility"
    CARE_CONTEXT = "care_context"


class EpisodicMemoryType(StrEnum):
    LIFE_STORY = "life_story"
    PERSONAL_EVENT = "personal_event"
    FAMILY_MEMORY = "family_memory"
    EMOTIONAL_MEMORY = "emotional_memory"
    CONVERSATION_TOPIC = "conversation_topic"


class CorrectionMemoryType(StrEnum):
    CORRECTION = "correction"


ALLOWED_MEMORY_TYPES: dict[str, set[str]] = {
    MemoryCategory.PROFILE.value: {memory_type.value for memory_type in ProfileMemoryType},
    MemoryCategory.EPISODIC.value: {memory_type.value for memory_type in EpisodicMemoryType},
    MemoryCategory.CORRECTION.value: {memory_type.value for memory_type in CorrectionMemoryType},
}
