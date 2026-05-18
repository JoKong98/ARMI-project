# Memory Worker Presentation README

## 1. Memory Worker의 역할

`memory-worker`는 세션이 끝난 뒤 Spring Boot로부터 환자와 Agent의 대화 로그를 전달받아 장기기억 후보를 추출하고, 이를 임베딩 벡터로 변환해 장기기억 저장소에 적재하는 독립 FastAPI 서비스입니다.

실시간 Agent 루프는 환자의 현재 발화에 응답하고 actionPlan을 만드는 역할에 집중하고, Memory Worker는 응답 이후의 후처리 파이프라인으로 분리되어 있습니다. 이 구조 덕분에 장기기억 추출, LLM 호출, 임베딩, Vector Search upsert가 실시간 응답 지연에 직접 영향을 주지 않습니다.

```text
Session ended
  -> Spring Boot reads session messages from DB
  -> POST /internal/api/v1/agent/memory/session
  -> Memory Worker returns 202 Accepted
  -> Background task extracts memories
  -> Metadata DB stores memory records
  -> Embedding model creates vectors
  -> Vector Search stores searchable datapoints
  -> optional Spring BE memory sync
```

핵심 구현 위치:

| 역할 | 파일 |
| --- | --- |
| API 엔드포인트 | `memory-worker/app/api/routes_memory.py` |
| 전체 처리 오케스트레이션 | `memory-worker/app/services/memory_worker_service.py` |
| LLM 장기기억 추출 | `memory-worker/app/services/memory_extractor.py` |
| 추출 프롬프트 | `memory-worker/app/prompts/memory_extraction.py` |
| 카테고리/타입 정의 | `memory-worker/app/memory_types.py` |
| 검증/중복 제거 | `memory-worker/app/validators/memory_validator.py` |
| 메타데이터 저장 | `memory-worker/app/services/metadata_store.py` |
| 임베딩 생성 | `memory-worker/app/clients/embedding_client.py` |
| 벡터 저장 | `memory-worker/app/clients/vector_search_client.py` |
| DB 스키마 | `memory-worker/db/memory_schema.sql` |

## 2. Agent 루프와의 관계

Agent는 실시간 대화 중 다음 일을 수행합니다.

- 환자 발화의 의도 파악
- 필요한 context/tool 조회
- 환자에게 줄 `responseText` 생성
- Spring이 실행할 `actionPlan`과 `payload` 생성

반면 Memory Worker는 세션 종료 후 다음 일을 수행합니다.

- 세션 전체 대화를 시간순 transcript로 변환
- 장기적으로 다시 쓸 만한 환자 정보만 추출
- 일회성 요청, 의료 판단, 시스템 내부 정보 제거
- 메타데이터와 근거 메시지 ID 저장
- 검색 가능한 embedding vector 생성 및 저장

즉 Agent는 현재 요청을 처리하는 planner이고, Memory Worker는 다음 세션에서 검색될 수 있는 장기기억 인덱스를 만드는 ingestion pipeline입니다.

## 3. API 수신 방식

Spring Boot는 세션 종료 후 DB에서 세션 메시지를 읽어 Memory Worker로 전달합니다.

```http
POST /internal/api/v1/agent/memory/session
X-Internal-Token: ...
Content-Type: application/json
```

요청 payload의 주요 필드:

```json
{
  "sessionId": 5001,
  "patientId": 201,
  "tabletId": "TAB-01",
  "bedStationId": 5,
  "startedAt": "2026-05-14T09:00:00+09:00",
  "endedAt": "2026-05-14T11:00:00+09:00",
  "messages": [
    {
      "chatMessageId": 9000,
      "requestId": 7000,
      "speaker": "USER",
      "text": "...",
      "intent": null,
      "taskType": null,
      "createdAt": "2026-05-14T09:00:00+09:00"
    }
  ]
}
```

엔드포인트는 요청을 받으면 즉시 `202 Accepted`를 반환하고, 실제 추출/임베딩/저장은 FastAPI background task에서 수행합니다.

## 4. 전체 처리 흐름

`MemoryWorkerService.process_session_memory()` 기준의 실제 처리 순서는 다음과 같습니다.

```text
1. messages empty check
2. build_transcript(messages)
3. extractor.extract(request, transcript)
4. filter_valid_memories(raw_memories)
5. deduplicate_memories(valid_memories)
6. metadata_store.save(...)
7. embedding_client.embed(memory.content)
8. vector_search_client.upsert(...)
9. optional spring_be_client.save_memory(...)
10. log Stored memory
```

### 4.1 Transcript 생성

`build_transcript()`는 메시지를 `createdAt` 기준으로 정렬한 뒤, LLM이 읽기 쉬운 한 줄 단위 transcript로 변환합니다.

```text
[requestId=7000, chatMessageId=9000] USER: ...
[requestId=7001, chatMessageId=9001] AI: ...
```

이때 source ID를 transcript에 포함하기 때문에, LLM이 추출한 기억은 나중에 `sourceRequestIds`, `sourceChatMessageIds`로 원문 근거를 추적할 수 있습니다.

### 4.2 장기기억 추출

운영 모드에서 `MEMORY_EXTRACTOR_PROVIDER=llm`이면 `LlmMemoryExtractor`가 OpenAI-compatible `/chat/completions` API를 호출합니다.

LLM 호출 설정:

- `temperature=0`: 같은 입력에 대해 최대한 안정적인 추출
- `response_format={"type": "json_object"}`: JSON 응답 강제
- `options.num_ctx`: 긴 세션 transcript 처리를 위한 context 크기 설정
- `json_repair`: LLM JSON 응답이 약간 깨져도 복구 시도

추출 결과는 반드시 다음 구조를 따릅니다.

```json
{
  "memories": [
    {
      "memoryCategory": "PROFILE",
      "memoryType": "preference",
      "content": "선호하는 음료는 사과 주스임",
      "chunkText": "사과 주스를 좋아함",
      "evidenceSnippet": "...",
      "sourceRequestIds": [7000],
      "sourceChatMessageIds": [9000],
      "importance": 1,
      "confidence": 0.95
    }
  ]
}
```

## 5. 장기기억으로 저장하는 대상

Memory Worker는 모든 대화를 저장하지 않습니다. 프롬프트는 "나중에 환자 맞춤 응답이나 돌봄 맥락 검색에 다시 쓸 수 있는 durable memory"만 뽑도록 제한합니다.

### 5.1 PROFILE

PROFILE은 환자 케어에 반복적으로 영향을 주는 현재 성향/상태 정보입니다.

| type | 의미 | 예시 |
| --- | --- | --- |
| `preference` | 선호 | 사과 주스를 좋아함 |
| `dislike` | 싫어하거나 거부하는 것 | 죽, 미음, 씹을 수 없는 음식 거부 |
| `routine` | 일과 또는 습관 | 아침 걷기, 낮잠 시간 |
| `communication` | 소통 방식 | 큰 소리로 천천히 말해야 이해함 |
| `accessibility` | 신체 제약/접근성 | 오른손 사용 어려움, 왼손잡이 |
| `care_context` | 케어 배경 | 입원 후 밤 환경에 민감함 |

### 5.2 EPISODIC

EPISODIC은 환자의 삶의 이야기, 가족, 감정, 반복 대화 주제처럼 대화 맥락을 풍부하게 만드는 기억입니다.

| type | 의미 | 예시 |
| --- | --- | --- |
| `life_story` | 직업, 고향, 인생 배경 | 40년간 부산에서 어부로 일함 |
| `personal_event` | 특정 과거 사건/경험 | 새벽 조업과 가족이 기다리던 일상 |
| `family_memory` | 가족 관계/가족 사건 | 딸 셋, 손자 두 명 |
| `emotional_memory` | 감정 반응/정서 | 손자를 보는 기대감이 큼 |
| `conversation_topic` | 즐겨 이야기하는 주제 | 조선시대 역사 소설, 정치/사회 뉴스 |

### 5.3 CORRECTION

CORRECTION은 환자가 이전에 말한 사실을 명시적으로 정정하거나 취소할 때 저장합니다.

예를 들어 "아까 사과 주스를 좋아한다고 했는데 사실은 오렌지 주스가 좋아" 같은 발화는 기존 선호 기억을 그대로 추가하는 것이 아니라 `correction` 타입으로 남겨야 합니다.

## 6. 저장하지 않는 대상

프롬프트와 validator는 다음 내용을 장기기억에서 제외합니다.

- "물 가져다줘", "간호사 불러줘" 같은 일회성 action request
- 이미 완료된 작업 상태
- LLM의 추측
- 진단, 처방, 치료 지시 같은 의료 판단
- 주민번호, 전화번호 등 불필요한 민감 식별자
- 내부 시스템, 로봇 제어, tool 실행 세부 정보

validator 기준으로는 다음 조건도 통과해야 합니다.

- `confidence >= 0.7`
- `importance >= 1`
- `content`와 `chunkText`가 비어 있지 않을 것
- source request/chat message ID가 존재할 것
- `content` 길이가 500자 이하일 것
- category/type 조합이 허용 목록에 있을 것
- 동일 `content` 중복은 1개만 남길 것

## 7. content와 chunkText의 차이

추출 결과는 `content`와 `chunkText`를 함께 가집니다.

| 필드 | 목적 |
| --- | --- |
| `content` | 사람이 읽고 DB에서 확인하기 좋은 장기기억 문장 |
| `chunkText` | embedding 검색 품질을 높이기 위한 짧고 검색 친화적인 텍스트 |

현재 구현은 `embedding_client.embed(memory.content)`를 호출하므로 실제 벡터는 `content` 기준으로 생성됩니다. `chunkText`는 Spring BE 동기화 payload와 메타데이터에 함께 저장되어, 검색 설명/표시/추후 임베딩 전략 변경에 사용할 수 있습니다.

## 8. 메타데이터 저장

운영 모드에서 `MEMORY_METADATA_STORE=postgres`이면 `patient_memories` 테이블에 저장합니다.

주요 저장 필드:

- `memory_id`: UUID primary key
- `patient_id`, `session_id`: 환자/세션 기준 조회용
- `source_request_ids`, `source_chat_message_ids`: 원문 근거 추적
- `memory_category`, `memory_type`: 기억 분류
- `content`, `chunk_text`, `evidence_snippet`: 기억 내용과 근거
- `importance`, `confidence`: 추출 신뢰도와 중요도
- `memory_hash`: 중복 방지용 hash
- `vector_datapoint_id`: Vector Search datapoint ID
- `embedding_model`: 사용한 embedding model

중복 방지는 `patient_id + memory_hash` 기준입니다. 같은 환자에게 같은 category/type/content가 다시 들어오면 새 row를 계속 만들지 않고 기존 row의 근거, 중요도, 신뢰도를 갱신합니다.

```sql
CREATE UNIQUE INDEX uq_patient_memories_patient_hash_active
  ON patient_memories(patient_id, memory_hash)
  WHERE deleted_at IS NULL;
```

## 9. 임베딩과 벡터 저장

운영 모드에서 `MEMORY_EMBEDDING_PROVIDER=vertex`이면 Vertex AI embedding model을 사용합니다.

```text
memory.content
  -> VertexEmbeddingClient.embed(...)
  -> embedding vector
  -> VertexVectorSearchClient.upsert(...)
```

Vector Search upsert 시에는 vector와 함께 restrict metadata를 넣습니다.

```json
{
  "patient_id": ["201"],
  "memory_category": ["PROFILE"],
  "memory_type": ["preference"]
}
```

이 restrict metadata 덕분에 나중에 Agent가 장기기억을 검색할 때 환자별, 카테고리별, 타입별 필터링을 할 수 있습니다.

## 10. Spring BE 동기화

`SPRING_BE_BASE_URL`과 `AGENT_TO_SPRING_TOKEN`이 설정되어 있으면 Memory Worker는 저장된 기억을 Spring BE에도 전달합니다.

```http
POST /internal/api/v1/agent/memories
```

전달 payload에는 datapoint ID, 환자/세션 ID, category/type, content, chunkText, evidence, source IDs, embedding model 등이 포함됩니다. Vector Search에는 벡터가 저장되고, Spring BE에는 서비스 조회와 관리에 필요한 메타데이터가 동기화되는 구조입니다.

## 11. smoke_large_session.py 테스트 의미

`memory-worker/scripts/smoke_large_session.py`는 긴 세션 대화를 Memory Worker API로 보내는 smoke test입니다.

테스트 목적:

- 긴 transcript가 LLM extractor까지 전달되는지 확인
- 장기기억 후보가 여러 category/type으로 분리되는지 확인
- validator 통과 후 저장 로그가 남는지 확인
- embedding/vector upsert 흐름에서 오류가 없는지 확인

테스트 실행 시 사용자가 확인한 로그는 `Stored memory` 로그입니다. 이는 추출, 검증, 중복 제거, metadata 저장, embedding 생성, vector upsert까지 완료된 기억만 출력됩니다.

## 12. 테스트 결과 해석

사용자가 제공한 테스트 로그에서는 총 14개의 장기기억이 저장되었습니다.

```text
PROFILE: 7개
EPISODIC: 7개
CORRECTION: 0개
```

### 12.1 PROFILE로 저장된 기억

| type | 저장된 내용 | 해석 |
| --- | --- | --- |
| `preference` | 선호하는 음료는 사과 주스임 | 환자 맞춤 응답이나 음료 요청 상황에서 재사용 가능한 선호 정보 |
| `dislike` | 죽은 싫어하며 너무 싱거운 음식을 거부함 | 선호와 분리된 거부 정보. 식사 관련 대화에서 중요한 제약 |
| `dislike` | 미음을 싫어하며 씹을 수 없는 음식을 거부함 | 같은 dislike라도 대상이 다르므로 별도 기억으로 저장 |
| `routine` | 매일 아침 30분 걷고 오후 1시에서 2시 사이 낮잠 | 일과 기반 대화, 스케줄 안내, 상태 확인에 활용 가능 |
| `communication` | 큰 소리로 천천히 말해야 잘 이해함 | Agent 응답 스타일 조정에 직접 유용한 정보 |
| `accessibility` | 오른손 사용이 어렵고 왼손잡이임 | tablet/robot interaction, 물건 전달 방향 같은 맥락에 유용 |
| `care_context` | 입원 후 잠이 잘 안 와 밤 환경에 민감함 | 환자의 병원 생활 맥락. 단, 치료 지시가 아니라 본인 진술 기반 배경 정보 |

이 결과에서 중요한 점은 preference와 dislike가 합쳐지지 않았다는 점입니다. 프롬프트가 "선호와 거부는 반드시 분리"하도록 지시하기 때문에, 사과 주스 선호와 죽/미음 거부가 각각 독립 기억으로 저장되었습니다.

### 12.2 EPISODIC으로 저장된 기억

| type | 저장된 내용 | 해석 |
| --- | --- | --- |
| `life_story` | 40년 동안 부산에서 어부로 일함 | 직업/삶의 배경이므로 life_story |
| `family_memory` | 딸 셋, 막내가 주로 방문, 손자 두 명 | 가족 관계와 방문 맥락 |
| `emotional_memory` | 아내가 하늘나라에 있지만 딸들이 챙겨줘 괜찮고 손자를 기대함 | 단순 가족 사실보다 감정 반응이 중심 |
| `conversation_topic` | 역사 소설, 특히 조선시대 이야기를 좋아함 | 반복 대화 주제로 활용 가능한 관심사 |
| `personal_event` | 40년간 어부로 일하며 새벽 조업과 가족이 기다리는 일상이 좋았음 | 구체적인 과거 경험 |
| `conversation_topic` | 뉴스를 매일 챙겨보고 정치/사회 이슈에 관심 있음 | 현재 대화 주제 선호 |
| `personal_event` | 입원 후 밤에 잠이 잘 안 와 환경에 민감해졌고 안대를 원함 | 입원 이후의 구체적 경험 |

EPISODIC은 "환자를 사람답게 기억하기 위한 맥락"에 가깝습니다. 다음 대화에서 Agent가 환자의 어부 시절, 가족, 손자, 역사 소설, 뉴스 관심사를 자연스럽게 활용할 수 있습니다.

### 12.3 confidence와 importance 해석

로그의 대부분은 `importance=1`, `confidence=0.8~0.95`입니다.

- `importance=1`: 저장할 가치가 있는 최소 중요도. 현재 프롬프트 예시도 importance 1을 기본 형태로 안내합니다.
- `confidence=0.95`: 발화에서 매우 명확하게 드러난 기억
- `confidence=0.8`: 소통 방식처럼 대화 맥락상 추출 가능하지만 표현이 조금 덜 직접적인 기억
- `confidence < 0.7`: validator에서 저장되지 않음

이번 로그는 모두 confidence threshold를 넘었기 때문에 저장되었습니다.

### 12.4 content와 chunkText 예시 해석

로그 예시:

```text
content=소통 방식: 큰 소리로 천천히 말해줘야 잘 이해하며 반복 확인을 원함
chunkText=큰 소리로 천천히 말해줘야 잘 이해함
```

`content`는 사람이 이해하기 좋은 완성 문장이고, `chunkText`는 검색 키워드가 잘 잡히도록 압축한 텍스트입니다. 발표에서는 `content`가 DB에 저장되는 장기기억 본문이고, `chunkText`는 벡터 검색 친화적인 요약이라고 설명하면 됩니다.

## 13. 이번 테스트에서 확인된 장점

1. 장기기억 대상과 일회성 요청이 분리됨

환자의 취향, 일과, 가족, 과거 경험은 저장되었지만 단순 응답 문장이나 시스템 내부 정보는 저장 로그에 나타나지 않았습니다.

2. 같은 세션 안에서도 category/type이 세분화됨

음식 거부, 소통 방식, 신체 제약, 케어 배경, 가족 기억, 감정 기억, 대화 주제가 서로 다른 type으로 저장되었습니다.

3. 검색 품질을 고려한 semantic label이 붙음

`선호하는 음료`, `싫어하거나 거부하는 것`, `일과 또는 습관`, `소통 방식`, `신체 제약`, `케어 배경`, `직업`, `가족`, `관심사`처럼 검색에 유리한 라벨이 `content` 앞에 붙었습니다.

4. 환자별 vector filtering이 가능한 형태로 저장됨

Vector Search upsert 시 `patient_id`, `memory_category`, `memory_type` restrict가 들어가므로, 나중에 Agent가 특정 환자의 장기기억만 검색할 수 있습니다.

## 14. 발표용 요약

Memory Worker는 세션 종료 후 DB의 대화 데이터를 받아 장기기억 ingestion을 수행하는 별도 서비스입니다. 실시간 Agent 루프와 분리되어 있기 때문에 환자 응답 latency를 늘리지 않으면서, 세션 전체 맥락을 기반으로 더 안정적인 기억 추출을 할 수 있습니다.

처리 과정은 `세션 transcript 생성 -> LLM 기반 장기기억 추출 -> validator/dedup -> metadata DB 저장 -> embedding 생성 -> Vector Search upsert -> Spring BE 동기화` 순서입니다. 장기기억은 PROFILE, EPISODIC, CORRECTION으로 나뉘며, PROFILE은 환자의 반복 케어에 필요한 선호/거부/일과/소통/접근성/케어 배경을 저장하고, EPISODIC은 직업/가족/감정/대화 주제/개인 경험을 저장합니다.

이번 `smoke_large_session.py` 테스트에서는 사과 주스 선호, 죽/미음 거부, 아침 걷기와 낮잠 습관, 큰 소리로 천천히 말해야 하는 소통 방식, 오른손 사용 어려움, 입원 후 밤 환경 민감도 같은 PROFILE 기억과, 40년간 부산 어부로 일한 삶의 배경, 딸과 손자 관련 가족 기억, 조선시대 역사 소설과 뉴스 관심사 같은 EPISODIC 기억이 추출되었습니다. 이는 Memory Worker가 단순 대화 로그를 저장하는 것이 아니라, 다음 세션에서 Agent가 환자 맞춤 응답에 활용할 수 있는 검색 가능한 장기기억으로 변환하고 있음을 보여줍니다.

## 15. 발표 Q&A 포인트

### Q1. 왜 Agent가 바로 기억을 저장하지 않고 Memory Worker로 분리했나요?

실시간 Agent 루프는 응답 latency가 중요합니다. 장기기억 추출은 세션 전체 transcript를 읽고 LLM, embedding, vector upsert를 수행하므로 무겁고 실패 가능성도 있습니다. 그래서 세션 종료 후 비동기 worker로 분리해 실시간 응답과 저장 파이프라인의 장애 범위를 나눴습니다.

### Q2. 모든 대화를 벡터 DB에 넣으면 안 되나요?

그렇게 하면 일회성 요청, 잡담, 잘못된 추측, 민감 정보까지 검색 대상이 되어 다음 응답 품질이 떨어집니다. Memory Worker는 장기적으로 재사용할 정보만 추출하고, validator로 의료 판단/일회성 요청/낮은 confidence 정보를 걸러냅니다.

### Q3. PROFILE과 EPISODIC의 차이는 무엇인가요?

PROFILE은 현재 케어에 반복적으로 영향을 주는 환자 특성입니다. 예를 들어 선호, 거부, 일과, 소통 방식, 신체 제약이 여기에 들어갑니다. EPISODIC은 환자의 삶과 대화 맥락을 풍부하게 하는 기억입니다. 예를 들어 직업, 가족, 과거 경험, 감정, 관심 주제가 여기에 들어갑니다.

### Q4. 벡터 검색은 어떻게 환자별로 분리되나요?

Vector Search에 upsert할 때 `patient_id`, `memory_category`, `memory_type` restrict를 함께 저장합니다. 이후 검색 시 해당 환자의 datapoint만 대상으로 제한할 수 있습니다.

### Q5. 중복 기억은 어떻게 처리하나요?

세션 처리 중 같은 `content`가 반복되면 `deduplicate_memories()`가 하나만 남깁니다. DB 저장 시에는 `patient_id + category + type + normalized content`로 만든 `memory_hash`를 사용해 같은 환자의 동일 기억을 upsert 형태로 갱신합니다.
