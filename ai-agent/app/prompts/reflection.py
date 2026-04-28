REFLECTION_PROMPT = """
Check whether the planning response is solved, should retry, or should fallback.
Return only a JSON object with these fields:
- isProblemSolved: boolean
- shouldRetry: boolean
- reason: short Korean reason.
"""
