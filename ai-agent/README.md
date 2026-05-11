# AI Agent Server

병원 환자 요청을 해석해 Spring Boot가 실행할 `actionPlan`과 `payload`를 생성하는 FastAPI/LangGraph 기반 Agent 서버입니다.

Agent는 planner/responder 역할만 담당합니다. DB 저장, Redis 조회, Control PC 호출, 간호사 호출 실행, 로봇 제어는 Spring Boot와 Control PC의 책임입니다.

## 현재 진행 상태

현재 작업 범위는 `ai-agent` 폴더 내부로 제한되어 있습니다.

진행 완료:

- Tavily 기반 실제 Web Search client 연결
- Brave Search, Google Custom Search client 구조 추가
- 한국어 검색 및 한국 결과 우선 설정
- 뉴스성 query에 대해 `topic=news`, `time_range=day`, 한국 뉴스 도메인 제한 처리
- Web Search 결과 TTL cache 추가
- `sessionId` 기준 in-memory 연속 대화 맥락 유지
- INFO_REQUEST 답변 polish LLM 호출을 끌 수 있는 latency 옵션 추가
- `.env` 로컬 자동 로드
- 테스트 환경은 실제 `.env`와 분리해 mock client로 고정
- Docker image에 `.env`가 포함되지 않도록 `.dockerignore` 처리

현재 로컬 검증 상태:

- `python -m ruff check app tests`: 통과
- `python -m pytest -p no:cacheprovider`: `142 passed`
- Tavily 실제 API smoke test: 성공

## 책임 범위

Agent가 수행하는 일:

- `POST /internal/api/v1/agent/plan` 요청 수신
- 환자 발화 intent/taskType 분류
- entity 추출 및 참조 해석
- Runtime Tool 조회 client 호출
- 정보 요청 시 Web Search 호출
- Spring이 실행할 `actionPlan` 생성
- Spring이 사용할 `payload` 생성
- 환자에게 전달할 `responseText` 생성

Agent가 직접 하지 않는 일:

- DB 저장
- Redis 직접 조회
- Control PC 직접 호출
- 간호사 호출 직접 실행
- STT/TTS 처리
- YOLO/로봇 제어 실행
- 의료 진단, 처치, 치료 판단

## 실행

PowerShell 기준:

```powershell
cd C:\...\S14P31A208\ai-agent
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

Git Bash 기준:

```bash
cd /c/.../S14P31A208/ai-agent
source .venv/Scripts/activate
python -m uvicorn app.main:app --reload --port 8000
```

가상환경이 없다면:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Health check:

```bash
curl http://localhost:8000/health
```

## 5. 테스트 방법

```bash
cd /c/Users/SSAFY/Desktop/pjt3/S14P31A208/ai-agent
source .venv/Scripts/activate

python -m pytest -p no:cacheprovider
python -m ruff check .
```

## Internal API token split

Use separate tokens per direction:

- `SPRING_TO_AGENT_TOKEN`: Spring -> Agent request verification token.
- `AGENT_TO_SPRING_TOKEN`: Agent -> Spring Runtime Tool request token.
- `INTERNAL_API_TOKEN_HEADER`: shared internal token header name. Default: `X-Internal-Token`.

Legacy `SPRING_API_KEY` and `SPRING_API_KEY_HEADER` are not used by the internal API token split.

현재 테스트는 Mock client 기반으로 외부 API 없이 통과해야 합니다.

## 주요 환경 변수

| 이름 | 설명 | 기본값 |
| --- | --- | --- |
| `LLM_PROVIDER` | LLM provider. `mock`, `ollama_gemma`, `ollama_qwen` | `mock` |
| `OLLAMA_BASE_URL` | Ollama API base URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama 모델명. Ollama provider 사용 시 필수 | 없음 |
| `OLLAMA_TIMEOUT_SECONDS` | Ollama chat timeout | `30` |
| `OLLAMA_TEMPERATURE` | Ollama generation temperature | `0.1` |
| `OLLAMA_TOP_P` | Ollama top_p | `0.9` |
| `OLLAMA_THINK` | Ollama `think` 옵션 | `false` |
| `USE_MOCK_CLIENTS` | `true`면 Spring/Web Search mock 강제 사용 | `false` |
| `SPRING_BASE_URL` | Spring Runtime Tool base URL | 없음 |
| `SPRING_API_KEY` | 내부 API 인증 key | 없음 |
| `SPRING_API_KEY_HEADER` | 내부 API 인증 header | `X-Internal-Token` |
| `SPRING_TOOL_TIMEOUT_SECONDS` | Spring Runtime Tool timeout | `3` |
| `WEB_SEARCH_PROVIDER` | `mock`, `auto`, `tavily`, `brave`, `google` | `auto` |
| `TAVILY_API_KEY` | Tavily Search API key | 없음 |
| `WEB_SEARCH_API_KEY` | 공통 web search API key fallback | 없음 |
| `WEB_SEARCH_TIMEOUT_SECONDS` | Web Search timeout | `3` |
| `WEB_SEARCH_MAX_RESULTS` | 검색 결과 개수 | `5` |
| `WEB_SEARCH_DEPTH` | Tavily search depth | `basic` |
| `WEB_SEARCH_COUNTRY` | Tavily general 검색 국가 우선순위 | `south korea` |
| `WEB_SEARCH_NEWS_INCLUDE_DOMAINS` | 뉴스 query에서 제한할 도메인 목록 | 없음 |
| `WEB_SEARCH_CACHE_TTL_SECONDS` | Web Search cache TTL. `0`이면 비활성화 | `60` |
| `INFO_ANSWER_POLISH_ENABLED` | INFO_REQUEST 최종 답변 LLM polish 사용 여부 | `true` |
| `AGENT_SESSION_MEMORY_ENABLED` | `sessionId` 기준 in-memory 대화 맥락 유지 | `!USE_MOCK_CLIENTS` |
| `AGENT_SESSION_MEMORY_MAX_MESSAGES` | 세션별 저장할 최대 발화 수 | `20` |
| `LLM_TIMEOUT_SECONDS` | 일반 LLM timeout | `5` |
| `MAX_LOOP_COUNT` | LangGraph loop max count | `3` |
| `AGENT_LOOP_MONITORING` | 노드/plan/llm 로그를 남길지 여부 (`loop_logger`) | `false` |
| `AGENT_GCP_LOGGING_ENABLED` | GCP Cloud Logging 출력 연결 시도 여부 | `false` |
| `GCP_LOGGING_PROJECT` | Cloud Logging 프로젝트 ID (선택) | (비워둠) |
| `HTTPX_LOGGING_ENABLED` | `httpx` request/response 로그 활성화 여부 | `false` |
| `HTTPX_LOG_REQUEST_BODY` | httpx request body 샘플 로그 여부 | `false` |
| `HTTPX_LOG_RESPONSE_BODY` | httpx response body 샘플 로그 여부 | `false` |
| `HTTPX_LOG_MAX_BODY_BYTES` | body 샘플 문자열 최대 길이 | `2048` |

## Web Search

현재 실제 검색 provider로 Tavily 연결이 완료되어 있습니다.

동작 방식:

- `WEB_SEARCH_PROVIDER=tavily`면 Tavily Search API 사용
- `WEB_SEARCH_PROVIDER=auto`면 API key 존재 여부에 따라 Tavily, Brave, Google 순으로 선택
- 한국어 query는 한국어 snippet을 우선 사용
- `WEB_SEARCH_COUNTRY=south korea`는 Tavily `topic=general`일 때만 적용
- 뉴스성 query는 `topic=news`, `time_range=day`로 전환
- 뉴스 query에는 `WEB_SEARCH_NEWS_INCLUDE_DOMAINS`를 적용해 한국 언론 도메인을 제한 가능

Tavily smoke test:

```bash
python -c "import asyncio,json; from app.config import Settings,_build_web_search_client; c=_build_web_search_client(Settings()); r=asyncio.run(c.search({'query':'오늘 서울 날씨','topic':'general'})); print(json.dumps({'success':r.get('success'),'provider':r.get('provider'),'query':r.get('query'),'result_count':len(r.get('results') or []),'first_title':((r.get('results') or [{}])[0].get('title')),'error':r.get('error')}, ensure_ascii=False))"
```

성공 예:

```json
{
  "success": true,
  "provider": "tavily",
  "query": "오늘 서울 날씨",
  "result_count": 5,
  "first_title": "서울오늘 시간별 날씨",
  "error": null
}
```

GPU는 Web Search에 필요 없습니다. GPU가 필요한 부분은 Ollama로 Qwen/Gemma 모델을 실행하는 서버입니다.

## Ollama Qwen 실제 LLM

현재 Agent 설정은 `ollama_qwen`을 바라보도록 맞춰져 있습니다. 다만 실제 LLM 호출은 Ollama 서버가 떠 있어야 합니다.

로컬에서 테스트하려면:

```bash
ollama list
ollama run qwen3:30b-a3b-instruct-2507-q4_K_M "안녕"
```

Ollama API 확인:

```bash
curl http://localhost:11434/api/tags
```

Agent 설정 확인:

```bash
python -c "from app.config import Settings, build_dependencies; d=build_dependencies(Settings()); print(type(d.llm_client).__name__, d.settings.ollama_base_url, d.settings.ollama_model)"
```

현재 기대 출력:

```text
QwenOllamaLLMClient http://localhost:11434 qwen3:30b-a3b-instruct-2507-q4_K_M
```

GPU 서버에서 Ollama를 띄우는 경우:

```bash
OLLAMA_HOST=0.0.0.0:11434 ollama serve
ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M
```

그 후 `ai-agent/.env`:

```env
OLLAMA_BASE_URL=http://<GPU_VM_INTERNAL_IP>:11434
```

보안상 `11434` 포트는 전체 공개하지 말고, ai-agent가 접근하는 VM 또는 내부 VPC에서만 허용합니다.

## 연속 대화 맥락

`InMemoryConversationStore`가 추가되어 같은 `sessionId`의 최근 USER/AI 발화를 저장합니다.

흐름:

1. `run_agent_plan()` 진입 시 request의 `conversationHistory`와 in-memory store의 최근 history를 merge
2. graph 실행
3. 응답의 `responseText`와 사용자 발화를 store에 append
4. 다음 요청에서 같은 `sessionId`면 이전 발화를 참고

예:

1차 요청:

```json
{"sessionId":"S1","utterance":"휴대폰 줘"}
```

2차 요청:

```json
{"sessionId":"S1","utterance":"그거 가져다줘"}
```

Spring context tool이 빈 history를 반환해도 in-memory store에 남은 맥락으로 참조 해석이 가능합니다.

제약:

- 현재는 process-local memory입니다.
- 서버 재시작 시 사라집니다.
- GCP에서 uvicorn worker를 여러 개 띄우면 worker 간 공유되지 않습니다.
- 운영에서 강한 보장이 필요하면 Redis/DB 기반 session memory 또는 LangGraph checkpointer로 교체해야 합니다.

## Latency 옵션

현재 latency를 줄이기 위해 아래 옵션을 사용할 수 있습니다.

```env
INFO_ANSWER_POLISH_ENABLED=false
WEB_SEARCH_CACHE_TTL_SECONDS=60
```

효과:

- INFO_REQUEST에서 검색 결과를 다시 LLM으로 polish하는 단계를 생략
- 검색 결과가 같은 query/locale/room/bed 기준으로 TTL 동안 재사용됨
- 반복 async 호출에서 event loop를 매번 닫지 않아 호출 overhead 감소

trade-off:

- `INFO_ANSWER_POLISH_ENABLED=false`면 답변이 더 빠르지만 문장 품질은 polish LLM을 쓸 때보다 단순할 수 있습니다.

## API

### GET `/health`

인증 없이 health check를 수행합니다.

```bash
curl http://localhost:8000/health
```

### GET `/internal/api/v1/agent/health`

내부 health check입니다. `SPRING_API_KEY`가 설정되어 있으면 내부 token 검증을 수행합니다.

### POST `/internal/api/v1/agent/plan`

Spring이 환자 발화 텍스트를 전달하면 Agent가 LangGraph를 실행하고 Spring이 실행할 계획을 반환합니다.

요청 예:

```json
{
  "requestId": "REQ-001",
  "sessionId": "SESSION-001",
  "patientId": "PATIENT-001",
  "utterance": "휴대폰 좀 줘",
  "contextWindowSize": 5,
  "channel": "VOICE",
  "metadata": {
    "timestamp": "2026-04-24T10:00:00+09:00",
    "roomId": "ROOM-501",
    "bedId": "BED-01",
    "deviceId": "DEVICE-001"
  }
}
```

호출 예:

```bash
curl -X POST http://localhost:8000/internal/api/v1/agent/plan \
  -H "Content-Type: application/json" \
  -d '{"requestId":"REQ-001","sessionId":"SESSION-001","patientId":"PATIENT-001","utterance":"오늘 서울 날씨 알려줘","contextWindowSize":5,"channel":"VOICE","metadata":{"timestamp":"2026-04-24T10:00:00+09:00","roomId":"ROOM-501","bedId":"BED-01","deviceId":"DEVICE-001"}}'
```

## Runtime Tool

Runtime Tool은 Agent 판단을 위한 read-only 조회 도구입니다. Runtime Tool 자체는 `actionPlan`에 포함되지 않습니다.

### GET_RECENT_CONTEXT

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/context`
- 목적: 최근 대화 맥락 조회
- 현재 추가 보강: Spring context가 비어도 in-memory session history를 merge

### GET_OBJECT_POLICY

- Spring endpoint: `POST {SPRING_BASE_URL}/internal/api/v1/agent-tools/object-policy`
- 목적: 요청 물품 전달 가능 여부 검증
- `ALLOWED`: target object normalize 후 payload 생성
- `DANGEROUS` 또는 제한 물품: `POLICY_BLOCKED`
- `matchedObject == null`: `OBJECT_NOT_REGISTERED`

### WEB_SEARCH

- 실제 provider: Tavily 연결 완료
- fallback provider: mock
- 목적: 날씨, 뉴스 등 최신 정보 요청에 대한 read-only 검색
- actionPlan 포함 여부: 포함하지 않음

## Spring Action

`actionPlan`에는 Spring이 실제 실행해야 하는 action만 포함합니다.

### SAVE_REQUEST_MISSION

- category: `SAVE`
- 목적: Spring이 요청 mission 저장
- payloadRef: `requestRecordPayload`

### INVOKE_CONTROL_PC

- category: `COMMAND`
- 목적: Spring이 Control PC에 로봇 실행 명령 전달
- payloadRef: `robotTaskPayload` 또는 `systemControlPayload`

### SAVE_STAFF_MESSAGE

- category: `SAVE`
- 목적: Spring이 의료진 전달 메시지 저장
- payloadRef: `staffPayload`

### TRIGGER_NURSE_CALL

- category: `EVENT`
- 목적: Spring이 간호사 호출 실행
- payloadRef: `nurseCallPayload`

## Docker와 GCP VM 배포

`Dockerfile` 기본값은 mock 실행입니다.

```dockerfile
LLM_PROVIDER=mock
USE_MOCK_CLIENTS=true
```

실제 Tavily/Ollama/Spring 연동은 container 실행 시 env로 주입해야 합니다.

이미지 빌드:

```bash
cd ai-agent
docker build -t care-agent:latest .
```

로컬 `.env`로 실행:

```bash
docker run --env-file .env -p 8000:8000 care-agent:latest
```

GCP VM에서 운영할 때 권장 구조:

- ai-agent container는 CPU VM에서도 실행 가능
- Ollama Qwen 모델은 GPU VM에서 별도 실행 권장
- ai-agent의 `OLLAMA_BASE_URL`은 GPU VM의 내부 IP를 사용
- `TAVILY_API_KEY`, `SPRING_API_KEY`는 image에 넣지 말고 env 또는 secret manager로 주입
- `.env`는 `.dockerignore`에 포함되어 image에 복사되지 않음
- `11434`는 외부 공개하지 말고 내부 VPC/firewall로 제한
- `8000`도 Spring 또는 gateway에서 접근하는 범위로 제한

예:

```env
LLM_PROVIDER=ollama_qwen
OLLAMA_BASE_URL=http://10.0.0.12:11434
OLLAMA_MODEL=qwen3:30b-a3b-instruct-2507-q4_K_M
USE_MOCK_CLIENTS=false
SPRING_BASE_URL=http://10.0.0.20:8080
WEB_SEARCH_PROVIDER=tavily
TAVILY_API_KEY=...
```

## 테스트

기본 테스트는 외부 API 없이 통과해야 합니다. `tests/conftest.py`에서 테스트 환경을 mock으로 고정합니다.

```bash
cd ai-agent
python -m ruff check app tests
python -m pytest -p no:cacheprovider
```

현재 확인 결과:

```text
All checks passed
142 passed
```

특정 테스트:

```bash
python -m pytest tests/test_web_search_client.py -p no:cacheprovider
python -m pytest tests/test_conversation_memory.py -p no:cacheprovider
python -m pytest tests/test_llm_client_ollama.py -p no:cacheprovider
```

## 남은 작업

운영 수준으로 가기 전 남은 결정사항:

- `SPRING_BASE_URL` 실제 endpoint 확정
- in-memory session store를 운영에서도 그대로 쓸지, Redis/DB 기반으로 바꿀지 결정
- Tavily 장애/timeout 시 사용자 응답 문구와 retry 정책 확정
- Secret Manager 또는 VM env 주입 방식 확정


## Query creator guidance

- Build the search query as a short retrieval query, not as a conversational sentence.
- Keep each query focused on a single intent.
- Preserve exact entity names, stock symbols, and uncommon compound terms.
- Move freshness and news constraints into `topic` and `time_range` when possible.
- Avoid filler such as `please`, `tell me`, or `explain easily` unless it changes retrieval.

## Search plan and cascade

- `INFO_REQUEST` query creation now supports a search plan:
  `query`, `backupQueries`, `exactTerms`, `aliasTerms`, `searchTopic`, `searchTimeRange`
- Web search execution now uses a multi-query cascade instead of a single query retry.

## Optional checkpointer

- Set `AGENT_GRAPH_CHECKPOINTER_ENABLED=true` to enable the in-memory LangGraph checkpointer.
- This does not change the current synchronous `/agent/plan` contract by itself, but it keeps
  graph checkpointing available for future async or resume-oriented flows.
