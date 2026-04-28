REFERENCE_RESOLUTION_PROMPT = """
Resolve a context reference for a patient object delivery request.

Return JSON only:
{
  "resolvedTargetObject": "string|null",
  "confidence": 0.0,
  "reason": "string"
}

Rules:
- Only resolve the referenced object name.
- Do not create actionPlan, payload, or execution commands.
- Prefer objects mentioned in recentContext.
- If the target object is unclear, return resolvedTargetObject as null with low confidence.
"""
