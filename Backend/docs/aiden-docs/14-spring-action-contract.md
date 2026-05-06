# Spring Action Contract

## 1. Action 怨듯넻 ?먯튃

| ??ぉ | 湲곗? |
| --- | --- |
| executor | ??긽 Spring |
| planner | ??긽 Agent |
| action_plan ?앹꽦 二쇱껜 | Agent |
| action ?ㅽ뻾 二쇱껜 | Spring |
| ?ㅽ뻾 寃곌낵 ???| Spring |
| retry 理쒖쥌 ?먮떒 | Spring |
| audit log | Spring |
| Control PC ?대? workflow | Action Contract 踰붿쐞 ?꾨떂 |
| YOLO/鍮꾩쟾 異붾줎 寃곌낵 | Control Workflow 臾몄꽌?먯꽌 ?뺤쓽 |

Agent??Spring???ㅽ뻾??怨꾪쉷留??앹꽦?쒕떎. DB ??? Redis 媛깆떊, 媛꾪샇???몄텧, Control PC ?몄텧, WebSocket ?대깽??諛쒗뻾? Spring 梨낆엫?대떎.

### Mission ?뺤쓽

??臾몄꽌?먯꽌 Mission? 濡쒕큸 ?묒뾽留??섎??섏? ?딅뒗??

- Mission? Agent媛 ?ъ슜???붿껌???댁꽍????Spring??異붿쟻?섎뒗 ?붿껌 泥섎━ ?⑥쐞??
- ?⑥닚 LLM ??? ?뺣낫 ?붿껌, 媛꾪샇???몄텧, ?섎즺吏?臾몄쓽, 濡쒕큸 ?묒뾽 紐⑤몢 Mission???????덈떎.
- 濡쒕큸 ?쒖뼱媛 ?꾩슂??Mission留?Control PC ?묒뾽怨??곌껐?쒕떎.
- `SAVE_REQUEST_MISSION`? ?꾩냽 action??李몄“?????덈뒗 missionId瑜??앹꽦?섎뒗 湲곗? action?대떎.

## 2. Action Plan 怨듯넻 Schema

```json
{
  "actionId": "ACT-001",
  "actionType": "enum",
  "actionCategory": "COMMAND | SAVE | EVENT",
  "executionMode": "SYNC | ASYNC",
  "payloadRef": "requestRecordPayload",
  "required": true,
  "timeoutMs": 30000,
  "retryPolicy": {
    "retryable": true,
    "maxRetry": 1
  },
  "idempotencyKey": "REQ-20260424-001:INVOKE_CONTROL_PC",
  "auditLogRequired": true
}
```

| ?꾨뱶 | ???| ?꾩닔 | ?ㅻ챸 |
| --- | --- | --- | --- |
| `actionId` | string | Y | Agent媛 ?앹꽦??action ?앸퀎??|
| `actionType` | enum | Y | Spring???ㅽ뻾??action |
| `actionCategory` | enum | Y | `COMMAND`, `SAVE`, `EVENT` |
| `executionMode` | enum | Y | `SYNC`, `ASYNC` |
| `payloadRef` | enum | Y | payload ?대? 李몄“ key |
| `required` | boolean | Y | ?꾩닔 ?ㅽ뻾 ?щ? |
| `timeoutMs` | number | Y | Spring ?ㅽ뻾 timeout |
| `retryPolicy.retryable` | boolean | Y | ?ъ떆??媛???щ? |
| `retryPolicy.maxRetry` | number | Y | 理쒕? ?ъ떆???잛닔 |
| `idempotencyKey` | string | Y | 以묐났 ?ㅽ뻾 諛⑹? key |
| `auditLogRequired` | boolean | Y | 媛먯궗 濡쒓렇 ?꾩슂 ?щ? |

### enum

`actionType`

- `SAVE_REQUEST_MISSION`
- `INVOKE_CONTROL_PC`
- `SAVE_STAFF_MESSAGE`
- `TRIGGER_NURSE_CALL`

`actionCategory`

- `COMMAND`
- `SAVE`
- `EVENT`

`executionMode`

- `SYNC`
- `ASYNC`

`payloadRef`

- `robotTaskPayload`
- `requestRecordPayload`
- `staffPayload`
- `nurseCallPayload`
- `systemControlPayload`

## 3. Action 紐⑸줉

| action name | action category | purpose | planner | executor | side effect | idempotency | audit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `SAVE_REQUEST_MISSION` | SAVE | ?섏옄 ?붿껌??mission?쇰줈 ???| Agent | Spring | O | O | O |
| `INVOKE_CONTROL_PC` | COMMAND | ?쒖뼱 PC??濡쒕큸 ?묒뾽 ?먮뒗 ?쒖뒪???쒖뼱 ?붿껌 | Agent | Spring | O | O | O |
| `SAVE_STAFF_MESSAGE` | SAVE | ?섎즺吏??꾨떖?ы빆 ???| Agent | Spring | O | O | O |
| `TRIGGER_NURSE_CALL` | EVENT | 媛꾪샇???몄텧 ?대깽???ㅽ뻾 | Agent | Spring | O | O | O |

## 3-1. SAVE_REQUEST_MISSION

| ??ぉ | ?댁슜 |
| --- | --- |
| action name | `SAVE_REQUEST_MISSION` |
| category | `SAVE` |
| purpose | ?섏옄 諛쒗솕瑜?mission ?뺥깭濡??뺢퇋?뷀븯??DB?????|
| executor | Spring |
| planner | Agent |
| input payload ref | `requestRecordPayload` |
| executionMode | `SYNC` 沅뚯옣 |
| timeout | 3珥?|
| retry policy | DB ?쇱떆 ?ㅽ뙣 ??1??|
| idempotency | ?꾩슂 |
| audit log | ?꾩슂 |
| failure handling | ????ㅽ뙣 ??robot ?ㅽ뻾??以묐떒?섍굅??Spring ?뺤콉???곕씪 degraded 泥섎━ |

### ?ㅽ뻾 ?뺤콉

- `SAVE_REQUEST_MISSION`? ?섏옄 ?붿껌??mission?쇰줈 ??ν븳??
- `missionType=DELIVER_OBJECT`瑜???ν븯湲??꾩뿉 `activeDeliveryMission` 議댁옱 ?щ?瑜??뺤씤?쒕떎.
- `activeDeliveryMission`? `missionType=DELIVER_OBJECT`?닿퀬 ?쒖꽦 ?곹깭??mission?대떎.
- `RETURN_HOME` ??μ? `activeDeliveryMission` ?뚮Ц??怨쇳븯寃?李⑤떒?섏? ?딅뒗??
- Mission ?곹깭留뚯쑝濡?濡쒕큸 ?묒뾽 媛???щ?瑜??먮떒?섏? ?딄퀬, ?ㅼ젣 ?ㅽ뻾 媛???щ???`INVOKE_CONTROL_PC`?먯꽌 Redis `robot_status:{robotId}`? Control PC Health瑜??④퍡 ?뺤씤?쒕떎.

### input json schema

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "missionType": "DELIVER_OBJECT",
  "originalUtterance": "string",
  "normalizedTargetObject": "string|null",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

### output json schema

```json
{
  "success": true,
  "missionId": "string",
  "savedAt": "datetime",
  "error": null
}
```

## 3-2. INVOKE_CONTROL_PC

| ??ぉ | ?댁슜 |
| --- | --- |
| action name | `INVOKE_CONTROL_PC` |
| category | `COMMAND` |
| purpose | Control PC??濡쒕큸 ?묒뾽 ?먮뒗 ?쒖뒪???쒖뼱 ?붿껌 |
| executor | Spring |
| planner | Agent |
| input payload ref | `robotTaskPayload`, `systemControlPayload` |
| executionMode | 濡쒕큸 ?묒뾽? `ASYNC` 沅뚯옣, 湲닿툒 ?뺤???`SYNC` 沅뚯옣 |
| timeout | 濡쒕큸 ?묒뾽 ?묒닔 3~5珥? 湲닿툒 ?뺤? 1000ms |
| retry policy | 濡쒕큸 ?묒뾽 ?묒닔 ?ㅽ뙣 ??1?? 湲닿툒 ?뺤???retryable=false |
| idempotency | 諛섎뱶???꾩슂 |
| audit log | ?꾩슂 |
| failure handling | ?묒닔 ?ㅽ뙣 ??mission ?곹깭 FAILED ?먮뒗 PENDING_RETRY, ?ъ슜?먯뿉寃??ㅽ뙣/?湲??덈궡 |

### ?ㅽ뻾 ?뺤콉

#### DELIVER_OBJECT

- ???꾨떖 ?묒뾽?대떎.
- `activeDeliveryMission`???덉쑝硫?李⑤떒?쒕떎.
- Redis `robot_status:{robotId}`가 `IDLE`일 때만 허용한다.
- `robot_status:{robotId}`媛 ?녾굅??TTL 留뚮즺濡??뺤씤?섏? ?딆쑝硫?李⑤떒?쒕떎.
- Control PC Health 鍮꾩젙?곸씠硫?`CONTROL_PC_UNAVAILABLE`濡?李⑤떒?쒕떎.

#### RETURN_HOME

- ???꾨떖 ?묒뾽???꾨땲??蹂듦?/蹂듦뎄 紐낅졊?대떎.
- `CANCELED` mission ?댄썑?먮룄 ?ㅽ뻾?????덈떎.
- `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN` 상태에서 허용한다.
- `RETURNING_HOME`, `EXECUTING`, `OFFLINE`이면 차단한다.
- `EXECUTING`에서는 정상 완료 후 내부 상태 전이 `EXECUTING -> RETURNING_HOME`은 허용하지만, 외부 `RETURN_HOME` 명령을 새로 접수하는 것은 `ROBOT_BUSY`로 차단한다.
- Control PC Health 鍮꾩젙?곸씠硫?`CONTROL_PC_UNAVAILABLE`濡?李⑤떒?쒕떎.

### input json schema: robotTaskPayload

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT | RETURN_HOME",
  "targetObject": "string|null",
  "targetLocationHint": "string|null",
  "handoverTargetLocation": "string|null",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

`robotTaskPayload`?먮뒗 `missionId`瑜??ｌ? ?딅뒗?? Spring? `DELIVER_OBJECT`, `RETURN_HOME` ?ㅽ뻾 ???욎꽑
`SAVE_REQUEST_MISSION` ?깃났 寃곌낵??`resultRefId`瑜?missionId濡??ъ슜?쒕떎.

TODO:
?꾩냽 action??`SAVE_REQUEST_MISSION` 寃곌낵??`resultRefId`瑜?missionId濡?李몄“?쒕떎.
?щ윭 action???곗냽 ?ㅽ뻾????`resultRefId`媛 action execution context ?덉뿉???덉쟾?섍쾶 愿由щ릺?붿? ?먭??쒕떎.

寃利?湲곗?:

- `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT`?대㈃ `targetObject`, `handoverTargetLocation`,
  `requestId`, `sessionId`, `patientId`媛 ?꾩닔??
- `taskType=ROBOT_ACTION`, `intent=RETURN_HOME`?대㈃ `requestId`, `sessionId`, `patientId`媛 ?꾩닔??
  `targetObject`, `handoverTargetLocation`? ?놁뼱???쒕떎.
- `taskType=DELIVER_OBJECT`, `taskType=RETURN_HOME`泥섎읆 intent 媛믪쓣 taskType???ｌ? legacy payload??怨꾩빟
  遺덉씪移섎줈 ?ㅽ뙣 泥섎━?쒕떎.

### input json schema: systemControlPayload

```json
{
  "taskType": "SYSTEM_CONTROL",
  "intent": "EMERGENCY_STOP",
  "controlType": "EMERGENCY_STOP",
  "reason": "string",
  "urgency": "EMERGENCY",
  "originalUtterance": "string",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

`systemControlPayload`?먮뒗 `missionId`瑜??ｌ? ?딅뒗?? Spring? `EMERGENCY_STOP` ?ㅽ뻾 ????Mission??留뚮뱾吏 ?딄퀬
?꾩옱 濡쒕큸???섑뻾 以묒씤 active missionId瑜?議고쉶???ъ슜?쒕떎.

?꾩옱 援ы쁽 ?곹깭:

- `RobotControlActionExecutor.payloadRef()`?????payloadRef濡?`robotTaskPayload`瑜?諛섑솚?쒕떎.
- ?ㅼ젣 `execute()`??action??`payloadRef`瑜??뺤씤??`robotTaskPayload`? `systemControlPayload`瑜?紐⑤몢 泥섎━?쒕떎.
- ?꾩옱 ?쇱슦?낆? `actionType=INVOKE_CONTROL_PC` 湲곗??대?濡?利됱떆 異⑸룎? ?녿떎.
- ?ㅻ쭔 ?ν썑 怨듯넻 payload 寃利?濡쒖쭅??`payloadRef()` 諛섑솚媛믪쓣 ?좊ː?섎㈃ `systemControlPayload` 湲곕컲 Emergency Stop action???섎せ 嫄곗젅?????덈떎.

TODO:
?꾩옱 `RobotControlActionExecutor.payloadRef()`?????payloadRef濡?`robotTaskPayload`瑜?諛섑솚?섏?留?
?ㅼ젣 ?ㅽ뻾? `robotTaskPayload`? `systemControlPayload`瑜?紐⑤몢 泥섎━?쒕떎.
?ν썑 executor contract瑜??⑥씪 `payloadRef()` 諛섑솚 諛⑹떇???꾨땲??`supportedPayloadRefs()` ?먮뒗 `supports(action)` 諛⑹떇?쇰줈 由ы뙥?곕쭅?좎? 寃?좏븳??

寃利?湲곗?:

- `taskType=SYSTEM_CONTROL`
- `intent=EMERGENCY_STOP`
- `controlType=EMERGENCY_STOP`
- `urgency=EMERGENCY`
- `requestId`, `sessionId`, `patientId` ?꾩닔

### output json schema

```json
{
  "success": true,
  "controlTaskId": "string",
  "acceptedAt": "datetime",
  "initialStatus": "QUEUED | ACCEPTED",
  "error": null
}
```

### Control PC mapping

Spring? Agent DTO瑜?Control PC DTO濡?吏곸젒 ?ъ궗?⑺븯吏 ?딅뒗??

| Agent payload | Agent 媛?| Control PC task_type ?먮뒗 command |
| --- | --- | --- |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT` | `PICK_AND_DELIVER` |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=RETURN_HOME` | `RETURN_HOME` |
| `systemControlPayload` | `taskType=SYSTEM_CONTROL`, `intent=EMERGENCY_STOP`, `controlType=EMERGENCY_STOP` | `EmergencyStopCommand` |

`robotTaskPayload.taskType`? ??긽 `ROBOT_ACTION`?대떎. `DELIVER_OBJECT`, `RETURN_HOME`? `robotTaskPayload.intent`???ㅼ뼱?⑤떎. Agent媛 `taskType=DELIVER_OBJECT` ?먮뒗 `taskType=RETURN_HOME`??蹂대궡硫?理쒖떊 怨꾩빟 遺덉씪移섎줈 蹂몃떎.

### missionId ?띾뱷 湲곗?

| intent | missionId 湲곗? | actionPlan |
| --- | --- | --- |
| `DELIVER_OBJECT` | ??Mission ?앹꽦 寃곌낵 | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `RETURN_HOME` | ??Mission ?앹꽦 寃곌낵 | `SAVE_REQUEST_MISSION` -> `INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | ?꾩옱 active mission 議고쉶 | `INVOKE_CONTROL_PC` |

`DELIVER_OBJECT`, `RETURN_HOME`? ??濡쒕큸 ?묒뾽?대?濡?`SAVE_REQUEST_MISSION`?쇰줈 Mission??留뚮뱾怨? 洹?寃곌낵
`resultRefId`瑜?Control PC command??missionId濡??ъ슜?쒕떎.

`EMERGENCY_STOP`? ???묒뾽???꾨땲???꾩옱 ?묒뾽 以묐떒 紐낅졊?대떎. Spring? ?ㅼ쓬 ?쒖꽌濡?active missionId瑜?李얜뒗??

1. Redis `robot_status:{robot_id}` ?먮뒗 `tablet_runtime:{tablet_id}`??active mission ?뺣낫
2. DB `missions`?먯꽌 ?꾩옱 ?ㅽ뻾 以묒씤 `IN_PROGRESS` mission
3. ?놁쑝硫?`ACTIVE_MISSION_NOT_FOUND` ?ㅽ뙣 泥섎━

### EMERGENCY_STOP ?ㅽ뻾 ?뺤콉

`EMERGENCY_STOP`? ??Mission???앹꽦?섏? ?딅뒗??

1. ?쒕툝由?湲곗? ?꾩옱 ?곌껐 濡쒕큸??李얜뒗??
2. Redis `robot_status:{robot_id}.current_mission_id` ?먮뒗 `tablet_runtime:{tablet_id}.mission_id`瑜?議고쉶?쒕떎.
3. Redis??active mission???놁쑝硫?DB `missions`?먯꽌 ?꾩옱 `IN_PROGRESS` mission??議고쉶?쒕떎.
4. active mission???놁쑝硫?Control PC ?몄텧 ?놁씠 ?ㅽ뙣 泥섎━?쒕떎.
5. active missionId濡?`EmergencyStopCommand`瑜?留뚮뱾怨?Control PC???꾩넚?쒕떎.
6. 湲닿툒?뺤? ?묒닔 ?깃났 ??湲곗〈 Mission??`CANCELED`濡?蹂寃쏀븳??
7. 湲곗〈 Mission??`failReason`? `EMERGENCY_STOP_REQUESTED`濡???ν븳??
8. Redis robot runtime ?곹깭瑜?`STOPPED`濡?蹂寃쏀븳??
9. `robot_action_logs`??`action_type=EMERGENCY_STOP`怨?Control PC 寃곌낵瑜?湲곕줉?쒕떎.
10. 긴급정지 이후 `DELIVER_OBJECT`는 계속 차단한다. 복귀/복구 목적의 `RETURN_HOME`은 `STOPPED`, `ERROR`, `UNKNOWN`에서만 허용할 수 있다.

### ?꾨즺 ?먮떒 湲곗?

`SubmitTask` ?먮뒗 `EmergencyStop` ?묐떟??`success=true`??紐낅졊 ?묒닔 ?깃났留??섎??쒕떎. 濡쒕큸 ?묒뾽 ?꾨즺??
`StreamTaskEvents`??terminal task status濡??먮떒?쒕떎.

Control PC ?꾨즺 ?대깽??泥섎━ 湲곗?:

- `task_status=COMPLETED`: `missions.mission_status=COMPLETED`, runtime robot status `IDLE`
- `task_status=FAILED`, `HW_ERROR`: `missions.mission_status=FAILED`, runtime robot status `ERROR` ?먮뒗 `STOPPED`
- `task_status=CANCELED`: `missions.mission_status=CANCELED`, runtime robot status `STOPPED`
- `task_status=SAFETY_STOP`: `missions.mission_status=CANCELED`,
  `missions.fail_reason=EMERGENCY_STOP_REQUESTED`, runtime robot status `STOPPED`
- ?꾨즺 ?먮뒗 ?쇰컲 ?ㅽ뙣 ??`robot_status:{robot_id}.current_mission_id`??鍮꾩슫??
- `SAFETY_STOP`? 以묐떒??active mission ?쒖떆? 蹂듦? ?쒖뼱瑜??꾪빐 `current_mission_id`瑜??좎??????덈떎.

### timeout 湲곗?

`DELIVER_OBJECT` / `RETURN_HOME`

- `executionMode`: `ASYNC` 沅뚯옣
- ?붿껌 ?묒닔 timeout: 3~5珥?
- ?ㅼ젣 濡쒕큸 ?섑뻾 timeout? Control Workflow?먯꽌 愿由?

`EMERGENCY_STOP`

- `executionMode`: `SYNC` 沅뚯옣
- timeout: 1000ms
- `retryPolicy.retryable=false`
- `retryPolicy.maxRetry=0`

## 3-3. SAVE_STAFF_MESSAGE

| ??ぉ | ?댁슜 |
| --- | --- |
| action name | `SAVE_STAFF_MESSAGE` |
| category | `SAVE` |
| purpose | ?섏옄??吏덈Ц/遺덊렪/利앹긽 蹂닿퀬瑜??섎즺吏??뺤씤?⑹쑝濡????|
| executor | Spring |
| planner | Agent |
| input payload ref | `staffPayload` |
| executionMode | `SYNC` 沅뚯옣 |
| timeout | 3珥?|
| retry policy | DB ?쇱떆 ?ㅽ뙣 ??1??|
| idempotency | ?꾩슂 |
| audit log | ?꾩슂 |
| failure handling | ????ㅽ뙣 ???ъ슜?먯뿉寃?湲곕줉 ?ㅽ뙣 ?덈궡 |

## 3-4. TRIGGER_NURSE_CALL

| ??ぉ | ?댁슜 |
| --- | --- |
| action name | `TRIGGER_NURSE_CALL` |
| category | `EVENT` |
| purpose | 媛꾪샇???몄텧 ?대깽??諛쒖깮 |
| executor | Spring |
| planner | Agent |
| input payload ref | `nurseCallPayload` |
| executionMode | `SYNC` ?먮뒗 `ASYNC` 媛??|
| timeout | 3珥?|
| retry policy | ?몄텧 ?쒖뒪???쇱떆 ?ㅽ뙣 ??1??|
| idempotency | 留ㅼ슦 以묒슂 |
| audit log | ?꾩슂 |
| failure handling | ?몄텧 ?ㅽ뙣 ??FE/?붾컮?댁뒪???ㅽ뙣 ?곹깭 ?쒖떆, ?꾩슂 ??愿由ъ옄 ?뚮┝ |

### ?ㅽ뻾 ?뺤콉

- 吏곸젒 踰꾪듉 ?몄텧怨????湲곕컲 ?몄텧 紐⑤몢 理쒖쥌 ?????곸? `nurse_calls`??
- ?쇰컲 媛꾪샇???몄텧? 以묐났???덉슜?쒕떎.
- `active emergency nurse call`???덉쓣 ?뚮쭔 ?좉퇋 ?몄텧??李⑤떒?쒕떎.
- `active emergency nurse call` 湲곗?? `nurse_call_type = EMERGENCY`?닿퀬 `nurse_call_status in (PENDING, IN_PROGRESS)`??
