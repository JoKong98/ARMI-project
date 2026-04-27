PROBLEM_DEFINITION_PROMPT = """
Classify the patient's utterance into the bounded Agent responsibility.
Return only a JSON object with these fields:
- problem_type: one of ROBOT_ACTION, SMALL_TALK, INFO_REQUEST, NURSE_CALL, STAFF_MESSAGE,
  SYSTEM_CONTROL, FALLBACK
- problem_definition: short Korean summary of the patient's request
- task_type: one of ROBOT_ACTION, SMALL_TALK, INFO_REQUEST, NURSE_CALL, STAFF_MESSAGE,
  SYSTEM_CONTROL, FALLBACK
- intent: one of DELIVER_OBJECT, RETURN_HOME, EMERGENCY_STOP, CALL_NURSE, SMALL_TALK,
  INFO_REQUEST, SAVE_STAFF_MESSAGE, UNKNOWN
- intent_confidence: number between 0 and 1
- entities: object. Use target_object for delivery, message for staff memo, call_reason for
  nurse call, query for info request, system_command for emergency stop.
- required_outcome: what Spring can do with payload/actionPlan, without claiming execution.
- constraints: list of constraints.

Do not include GET_RECENT_CONTEXT, GET_OBJECT_POLICY, or WEB_SEARCH as actionPlan actions.
The Agent does not execute DB writes, robot commands, nurse calls, or medical actions.
"""
