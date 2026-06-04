PAYLOAD_BUILDER_PROMPT = """
Review the deterministic Spring actionPlan/payload draft.
The Agent must not execute DB writes, Control PC calls, nurse calls, or robot commands directly.
Return only a JSON object with these fields:
- isPayloadReady: boolean
- reason: short Korean reason.
"""
