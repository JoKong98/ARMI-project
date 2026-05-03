from __future__ import annotations

from dataclasses import dataclass

from app.schemas.enums import Intent, TaskType

VALID_TASK_INTENT_PAIRS = {
    TaskType.ROBOT_ACTION.value: {Intent.DELIVER_OBJECT.value, Intent.RETURN_HOME.value},
    TaskType.STAFF_MESSAGE.value: {Intent.SAVE_STAFF_MESSAGE.value},
    TaskType.NURSE_CALL.value: {Intent.CALL_NURSE.value},
    TaskType.SYSTEM_CONTROL.value: {Intent.EMERGENCY_STOP.value},
    TaskType.INFO_REQUEST.value: {Intent.INFO_REQUEST.value},
    TaskType.SMALL_TALK.value: {Intent.SMALL_TALK.value},
    TaskType.FALLBACK.value: {Intent.UNKNOWN.value},
}

CANONICAL_TASK_TYPE_BY_INTENT = {
    Intent.DELIVER_OBJECT.value: TaskType.ROBOT_ACTION.value,
    Intent.RETURN_HOME.value: TaskType.ROBOT_ACTION.value,
    Intent.SAVE_STAFF_MESSAGE.value: TaskType.STAFF_MESSAGE.value,
    Intent.CALL_NURSE.value: TaskType.NURSE_CALL.value,
    Intent.EMERGENCY_STOP.value: TaskType.SYSTEM_CONTROL.value,
    Intent.INFO_REQUEST.value: TaskType.INFO_REQUEST.value,
    Intent.SMALL_TALK.value: TaskType.SMALL_TALK.value,
    Intent.UNKNOWN.value: TaskType.FALLBACK.value,
}

EXECUTION_INTENTS = {
    Intent.DELIVER_OBJECT.value,
    Intent.RETURN_HOME.value,
    Intent.SAVE_STAFF_MESSAGE.value,
    Intent.CALL_NURSE.value,
    Intent.EMERGENCY_STOP.value,
}


@dataclass(frozen=True)
class TaskIntentValidationResult:
    task_type: str
    intent: str
    valid: bool
    repaired: bool = False
    fallback_required: bool = False
    reason: str | None = None


def is_valid_task_intent_pair(task_type: str | None, intent: str | None) -> bool:
    if not isinstance(task_type, str) or not isinstance(intent, str):
        return False
    return intent in VALID_TASK_INTENT_PAIRS.get(task_type, set())


def guard_task_intent_pair(
    task_type: str | None,
    intent: str | None,
) -> TaskIntentValidationResult:
    task_type_value = _enum_or_default(TaskType, task_type, TaskType.FALLBACK.value)
    intent_value = _enum_or_default(Intent, intent, Intent.UNKNOWN.value)

    if is_valid_task_intent_pair(task_type_value, intent_value):
        return TaskIntentValidationResult(
            task_type=task_type_value,
            intent=intent_value,
            valid=True,
        )

    canonical_task_type = CANONICAL_TASK_TYPE_BY_INTENT.get(intent_value)
    if (
        intent_value in {Intent.INFO_REQUEST.value, Intent.SMALL_TALK.value, Intent.UNKNOWN.value}
        and canonical_task_type is not None
        and is_valid_task_intent_pair(canonical_task_type, intent_value)
    ):
        return TaskIntentValidationResult(
            task_type=canonical_task_type,
            intent=intent_value,
            valid=True,
            repaired=True,
            reason="deterministic_non_execution_pair_repair",
        )

    if intent_value in EXECUTION_INTENTS:
        return TaskIntentValidationResult(
            task_type=TaskType.FALLBACK.value,
            intent=Intent.UNKNOWN.value,
            valid=False,
            fallback_required=True,
            reason="invalid_execution_task_intent_pair",
        )

    return TaskIntentValidationResult(
        task_type=TaskType.FALLBACK.value,
        intent=Intent.UNKNOWN.value,
        valid=False,
        fallback_required=True,
        reason="invalid_task_intent_pair",
    )


def _enum_or_default(enum_cls: type, value: str | None, default: str) -> str:
    if not isinstance(value, str):
        return default
    try:
        return enum_cls(value).value
    except ValueError:
        return default
