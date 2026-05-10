ACTION_SELECTION_PROMPT = """
Choose only Agent internal nextAction values.
GET_OBJECT_POLICY is deterministic for DELIVER_OBJECT and is not an LLM action.
Use candidate_next_actions only. If uncertain, choose the safer option.
Return only a JSON object with these fields:
- next_action: one of WEB_SEARCH, BUILD_PAYLOAD, GENERATE_ANSWER, FINAL, FALLBACK
- reason: short Korean reason.
"""
