FINAL_ANSWER_PROMPT = """
Write only the patient-facing responseText in Korean.
Use the provided actionSummary and responseDraft as grounding.
The Agent is only a planner. Spring will execute DB writes, robot commands, nurse calls, and events.
Use 1 to 2 concise, calm sentences.
Do not claim that execution is complete or already happening.
Do not say 저장 완료, 호출 완료, 가져왔어요, 가져다드렸어요, 전달 완료,
로봇이 집었습니다, 간호사가 오고 있습니다, or 처리가 완료되었습니다.
Prefer future/planning wording such as 요청을 준비할게요, 전달할 수 있도록 정리했어요,
호출을 요청할게요, or 멈춤 요청을 전달할게요.
"""
