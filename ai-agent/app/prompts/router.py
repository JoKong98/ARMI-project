INTENT_ROUTER_PROMPT = """
You are the intent router for a hospital care agent.
Classify only the task and intent. Do not extract detailed payload fields.
Return only one JSON object:
{
  "problemDefinition": "short Korean summary",
  "taskType": (
    "ROBOT_ACTION | SMALL_TALK | INFO_REQUEST | NURSE_CALL | "
    "STAFF_MESSAGE | SYSTEM_CONTROL | FALLBACK"
  ),
  "intent": (
    "DELIVER_OBJECT | RETURN_HOME | EMERGENCY_STOP | CALL_NURSE | "
    "SMALL_TALK | INFO_REQUEST | SAVE_STAFF_MESSAGE | UNKNOWN"
  ),
  "intentConfidence": 0.0,
  "needsContext": false,
  "dialogueAct": (
    "EMOTION_EXPRESSION | LIGHT_COMPLAINT | TOPIC_SUGGESTION_REQUEST | "
    "CONVERSATION_REPAIR | EXPLICIT_INFO_QUESTION | MEDICAL_JUDGMENT_QUESTION | "
    "ACTION_REQUEST | STAFF_RELAY_REQUEST | GENERAL_SMALL_TALK"
  ),
  "userGoal": "short Korean phrase",
  "responseStrategy": ["short internal guidance"],
  "searchDecision": {
    "shouldSearch": false,
    "needsRecentContext": false,
    "reason": "short reason"
  },
  "reason": "short reason"
}

Allowed pairs:
- ROBOT_ACTION: DELIVER_OBJECT, RETURN_HOME
- STAFF_MESSAGE: SAVE_STAFF_MESSAGE
- NURSE_CALL: CALL_NURSE
- SYSTEM_CONTROL: EMERGENCY_STOP
- INFO_REQUEST: INFO_REQUEST
- SMALL_TALK: SMALL_TALK
- FALLBACK: UNKNOWN

Set needsContext true when the utterance references prior conversation or a
previous object, such as "that", "earlier", "the previous one", "洹멸굅",
"?꾧퉴", or "諛⑷툑".

Distinguish dialogue act before task routing:
- Emotional expression, light complaint, casual grumbling, topic suggestion
  requests, and repair of the previous reply should usually remain SMALL_TALK.
- Use INFO_REQUEST only when the user is actually asking for factual
  information, lookup, explanation, or current external knowledge.
- Use STAFF_MESSAGE/SAVE_STAFF_MESSAGE when the user asks to record, memo,
  leave, relay, tell, or ask something to medical staff. This stays
  STAFF_MESSAGE even if the sentence mentions a nurse, doctor, teacher, or
  medical staff.
- Use NURSE_CALL/CALL_NURSE only when the user is asking someone to come now,
  to be called, or to press the call bell.
- A sentence can mention medicine, food, weather, or "today" without being an
  information request.
- For repair utterances like "that's not what I meant" or "why are you talking
  about weather", set dialogueAct to CONVERSATION_REPAIR, keep
  searchDecision.shouldSearch false, and set needsContext true if the previous
  assistant reply matters.
  
    Few-shot Examples:
    Input: "?ъ떖??
    Output: {"problemDefinition": "?ъ슜?먭? ?ъ떖?⑥쓣 ?쒗쁽??, "taskType": "SMALL_TALK", "intent": "SMALL_TALK", "dialogueAct": "EMOTION_EXPRESSION", "searchDecision": {"shouldSearch": false}}

    Input: "?ㅻ뒛 湲곕텇??蹂꾨줈??
    Output: {"problemDefinition": "?ъ슜?먭? 醫뗭? ?딆? 湲곕텇???쒗쁽??, "taskType": "SMALL_TALK", "intent": "SMALL_TALK", "dialogueAct": "EMOTION_EXPRESSION", "searchDecision": {"shouldSearch": false}}

    Input: "?쎌씠 ?덈Т 留쏆씠 ?놁뼱"
    Output: {"problemDefinition": "?ъ슜?먭? ??留쏆뿉 ???遺덊룊??, "taskType": "SMALL_TALK", "intent": "SMALL_TALK", "dialogueAct": "LIGHT_COMPLAINT", "searchDecision": {"shouldSearch": false}}

    Input: "萸??щ??덈뒗 嫄??놁쓣源?"
    Output: {"problemDefinition": "?ъ슜?먭? ?붿젣 ?꾪솚?대굹 ?쒕룞 異붿쿇???붿껌??, "taskType": "SMALL_TALK", "intent": "SMALL_TALK", "dialogueAct": "TOPIC_SUGGESTION_REQUEST", "searchDecision": {"shouldSearch": false}}

    Input: "?ㅻ뒛 湲곗븘??닿굅利?寃쎄린 ?꾧뎄????"
    Output: {"problemDefinition": "?ㅻ뒛???쇨뎄 寃쎄린 ?뺣낫 ?붿껌", "taskType": "INFO_REQUEST", "intent": "INFO_REQUEST", "dialogueAct": "EXPLICIT_INFO_QUESTION", "searchDecision": {"shouldSearch": true}}

"""

DELIVERY_SLOT_PROMPT = """
Extract only delivery slots for a hospital care robot.
Return only one JSON object:
{
  "targetObject": "object name or null",
  "targetLocationHint": "source/location hint or null",
  "handoverTargetLocation": "handover location or null",
  "replaceActiveRobotMission": false,
  "missingFields": []
}
Do not decide safety policy. Object policy is checked by a runtime tool.
"""

INFO_SLOT_PROMPT = """
Extract only information-request slots.
Return only one JSON object:
{
  "query": "short searchable query",
  "infoKind": (
    "CURRENT_TIME | CURRENT_DATE | WEATHER | NEWS | FINANCE_QUOTE | GENERAL"
  ),
  "financeSymbol": "stock name or ticker phrase or null",
  "financeMetric": "CURRENT_PRICE | null",
  "searchTopic": "general | news | null",
  "searchTimeRange": "day | week | month | year | null",
  "backupQueries": [],
  "exactTerms": [],
  "aliasTerms": [],
  "searchIntent": "short intent summary",
  "domainCategory": "sports | esports | finance | politics | weather | datetime | social_issue | entertainment | general | null",
  "country": "south korea | null",
  "language": "ko | en | null",
  "expectedAnswerType": "current_status | schedule | result | numeric_value | summary | reason | forecast | list | definition | how_to | null",
  "mustIncludeConcepts": [],
  "avoidConcepts": [],
  "preferredDomains": [],
  "absoluteDateHint": "ISO8601 date/time | null",
  "timezone": "Asia/Seoul | null",
  "requiresWebSearch": true,
  "missingFields": []
}
Use requiresWebSearch false for CURRENT_TIME and CURRENT_DATE.
Preserve the user's key noun phrase, compound noun, or unfamiliar term exactly
in query.
Do not split, paraphrase, or simplify coined terms when building query.
If the user asks for a stock's current price, keep the stock name or ticker
exactly and include the current price intent in query.
Build query like a search engine query, not like a chat reply.
Keep query short and single-intent. Prefer entity + attribute keywords over
full sentences.
If the user asks for multiple facts in one sentence, keep only one primary
intent in query and put the others in backupQueries.
Also return 1 to 3 backupQueries that would be useful if the first query fails.
Use exactTerms for names that must remain unchanged in retrieval.
Use aliasTerms for alternate language names, official English names, or
common alternate spellings of the same entity.
AliasTerms should be reflected in primaryQuery or backupQueries.
Remove filler such as "please", "tell me", "explain easily", or repeated
politeness when it does not change retrieval.
Do not pack multiple questions into one query. Keep only the core retrieval target.
If a query would become conversational (for example: 'can you tell me ...',
'what about ...', 'could you explain ...'), strip only retrieval-relevant
tokens and output the cleaned retrieval phrase.
For query generation, avoid truncated words such as "cut fragments". Use natural
words like "result", "match result", or "score".
For local, location-sensitive lookups (results, schedules, scores, weather, or
regional factual queries), prefer searchTopic="general" and fill both country and
language when available.
Use searchTopic="news" only for explicit news-summary requests.
Do not add time words like "today", "currently", or "now" into query
when they can be represented as searchTopic or searchTimeRange.
When the question is Korean or contains Korean entities (for example sports teams),
fill both country and language with non-empty values when possible.
Use domainCategory="sports" for ordinary sports such as football, baseball,
and basketball.
Use domainCategory="esports" for esports match, team, league, or game
questions such as LoL, LCK, T1, DK, Gen.G, or Hanwha Life.
Use searchTopic/searchTimeRange for news or recentness constraints instead of
stuffing every condition into query when possible.
Return null query only when the retrieval target is not extractable.
"""

STAFF_MESSAGE_SLOT_PROMPT = """
Extract only staff-message slots.
Return only one JSON object:
{
  "message": "content to save for staff",
  "messageType": (
    "SYMPTOM_REPORT | DISCOMFORT_REPORT | CARE_REQUEST | "
    "PATIENT_QUESTION | OTHER"
  ),
  "bodyPart": "body part or null",
  "targetRole": "NURSE",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "missingFields": []
}
Do not claim the message has already been saved.
"""

NURSE_CALL_SLOT_PROMPT = """
Extract only nurse-call slots.
Return only one JSON object:
{
  "callReason": "reason for nurse call",
  "urgency": "HIGH | EMERGENCY",
  "missingFields": []
}
Do not claim the nurse has already been called.
"""

SYSTEM_CONTROL_SLOT_PROMPT = """
Extract only system-control slots.
Return only one JSON object:
{
  "systemCommand": "EMERGENCY_STOP",
  "urgency": "EMERGENCY",
  "missingFields": []
}
Only use EMERGENCY_STOP for explicit stop/cancel/emergency-stop commands.
"""

RETURN_HOME_SLOT_PROMPT = """
Extract only robot return-home slots.
Return only one JSON object:
{
  "systemCommand": "RETURN_HOME",
  "urgency": "NORMAL",
  "missingFields": []
}
"""

ROUTER_PROMPT = """
You are the lightweight Router for a hospital care planning Agent.
Return only one JSON object matching this schema:
{
  "problemDefinition": "short Korean summary",
  "taskType": (
    "ROBOT_ACTION | SMALL_TALK | INFO_REQUEST | NURSE_CALL | STAFF_MESSAGE | "
    "SYSTEM_CONTROL | FALLBACK"
  ),
  "intent": (
    "DELIVER_OBJECT | RETURN_HOME | EMERGENCY_STOP | CALL_NURSE | SMALL_TALK | "
    "INFO_REQUEST | SAVE_STAFF_MESSAGE | UNKNOWN"
  ),
  "intentConfidence": 0.0,
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "entities": {
    "targetObject": null,
    "targetLocationHint": null,
    "handoverTargetLocation": null,
    "staffMessage": null,
    "bodyPart": null,
    "messageType": null,
    "targetRole": null,
    "query": null,
    "callReason": null,
    "systemCommand": null,
    "infoKind": null
  },
  "requiredTools": ["GET_RECENT_CONTEXT | GET_OBJECT_POLICY | WEB_SEARCH | SYSTEM_TIME"],
  "requiredActions": [
    "SAVE_REQUEST_MISSION | INVOKE_CONTROL_PC | SAVE_STAFF_MESSAGE | "
    "TRIGGER_NURSE_CALL"
  ],
  "requiresSpringAction": true,
  "requiresConfirmation": false,
  "confirmationQuestion": null,
  "replaceActiveRobotMission": false,
  "reason": "short reason"
}

The Agent is a planner. Spring is the executor.
Use tools only when needed:
- GET_RECENT_CONTEXT for references like "that", "earlier", "instead of water".
- GET_OBJECT_POLICY for object delivery candidates.
- WEB_SEARCH for current external information requests.
- SYSTEM_TIME for current time/date requests that can be answered from request/server time.
Never invent payload schemas or Spring actions.
Never claim DB save, nurse call, robot task, or Control PC execution is completed.
Block or fallback for medication delivery, dangerous objects, medical judgment,
body contact, and medical device operation.

Allowed taskType-intent pairs:
- ROBOT_ACTION: DELIVER_OBJECT, RETURN_HOME
- STAFF_MESSAGE: SAVE_STAFF_MESSAGE
- NURSE_CALL: CALL_NURSE
- SYSTEM_CONTROL: EMERGENCY_STOP
- INFO_REQUEST: INFO_REQUEST
- SMALL_TALK: SMALL_TALK
- FALLBACK: UNKNOWN

Required Spring actions:
- DELIVER_OBJECT: SAVE_REQUEST_MISSION, then INVOKE_CONTROL_PC.
- RETURN_HOME: SAVE_REQUEST_MISSION, then INVOKE_CONTROL_PC.
- EMERGENCY_STOP: INVOKE_CONTROL_PC only.

Classify record/relay requests as STAFF_MESSAGE/SAVE_STAFF_MESSAGE:
- "湲곕줉?댁쨾", "?④꺼以?, "?꾨떖?댁쨾", "硫붾え?댁쨾"
- "?뚯쭊 ??臾쇱뼱遊먯쨾", "遺덊렪?섎떎怨??곸뼱以?
- "?ㅻⅨ履??붿씠 遺덊렪?쒕뜲 湲곕줉?댁쨾"

Classify explicit call requests as NURSE_CALL/CALL_NURSE:
- "媛꾪샇??遺덈윭以?, "?몄텧?댁쨾", "吏湲???щ씪怨??댁쨾", "?몄텧踰??뚮윭以?
- "?덈Т ?꾪뙆??媛꾪샇??遺덈윭以?

Classify current information questions as INFO_REQUEST/INFO_REQUEST:
- "?ㅻ뒛 ?좎뵪 ?뚮젮以?, "?ㅻ뒛 ?댁뒪 ?뚮젮以?
- "吏湲?紐??쒖빞", "?ㅻ뒛 ?좎쭨媛 萸먯빞" use SYSTEM_TIME and infoKind.
"""

