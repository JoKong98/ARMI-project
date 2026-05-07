# Backend Codex 작업 지침

## 적용 범위

이 지침은 `Backend/` 디렉터리에만 적용한다.

명시적으로 요청받지 않은 한 `Backend/` 바깥 파일은 수정하지 않는다.

다음 영역은 수정하지 않는다.

- `Infra/`
- `Frontend/`
- `ai-agent/`
- Control PC 관련 외부 디렉터리
- `CLAUDE.md`
- `.claude/`

`CLAUDE.md`와 `.claude/`는 별도 팀 워크플로우용 파일이다.

관련 문서를 확인하지 않고 새 API path, DB table, Redis key, enum 값을 만들지 않는다.

secret, token, password, private key, 실제 운영 credential을 코드/문서/로그에 작성하지 않는다.

---

## 디렉터리 역할

| 경로 | 역할 |
| --- | --- |
| `AGENTS.md` | Codex 작업 진입점 / 문서 라우터 |
| `.codex/config.toml` | Codex 프로젝트 설정 / MCP 설정 |
| `GEMINI.md` | Gemini CLI 작업 진입점 / 문서 라우터 |
| `.gemini/setting.json` | Gemini CLI 프로젝트 설정 / MCP 설정 |
| `docs/aiden-docs/*.md` | Backend 구현 규칙, 계약, 설계 문서 |

---

## 항상 먼저 읽을 문서

Backend 코드를 작성하거나 수정하기 전에는 기본적으로 아래 문서를 먼저 확인한다.

1. `docs/aiden-docs/00-tech-stack.md`
2. `docs/aiden-docs/01-code-convention.md`
3. `docs/aiden-docs/02-project-structure.md`
4. `docs/aiden-docs/07-backend-architecture.md`
5. `docs/aiden-docs/11-code-map.md`
6. `docs/aiden-docs/18-tool-usage-rules.md`

작업이 문서 작성, PR 작성, 단순 질의처럼 코드 수정이 아닌 경우에는 해당 작업에 필요한 라우팅 문서만 읽어도 된다.

---

## Write Action Safety Rule

사용자가 명시적으로 요청하지 않는 한 아래 명령은 절대 실행하지 않는다.

- git add
- git commit
- git reset
- git restore
- git checkout
- git switch
- git rebase
- git merge
- git stash
- 파일 생성/수정/삭제 명령

사용자가 "계획", "분석", "정리", "커밋 메시지 작성", "PR 작성", "리뷰"를 요청한 경우에는 read-only 명령만 사용한다.

허용되는 read-only / 검증 명령:

- `git status`
- `git log`
- `git show`
- `git reflog`
- `rg`
- `fd`
- `jq`
- `rtk git diff`
- `rtk git diff --cached`
- `rtk git diff --stat`
- `rtk git diff --name-only`
- `./gradlew compileJava`
- `./gradlew test --tests "*관련테스트명*"`
- `rtk ./gradlew test`
- `rtk ./gradlew bootJar`

구현 파일을 열기 전에는 Serena MCP로 관련 symbol/class/method를 먼저 찾는다.

Windows PowerShell 환경에서는 `&&`를 사용하지 않는다.  
명령은 한 줄씩 실행하거나 PowerShell 문법에 맞게 작성한다.

---

## 문서 라우팅

### 기술 스택 / 의존성 / 빌드 설정

읽을 문서:

- `docs/aiden-docs/00-tech-stack.md`
- `docs/aiden-docs/04-env-variables.md`
- `docs/aiden-docs/17-test-build-rules.md`

반드시 읽는 경우:

- Gradle dependency, plugin, Java/Spring Boot version, build 설정을 수정할 때
- profile, application.yml, 환경변수, 외부 접속 설정을 확인하거나 수정할 때
- 테스트/빌드 실패 원인을 분석할 때

---

### 코드 작성 규칙

읽을 문서:

- `docs/aiden-docs/01-code-convention.md`
- `docs/aiden-docs/02-project-structure.md`
- `docs/aiden-docs/03-comment-convention.md`

반드시 읽는 경우:

- Java 클래스, 메서드, DTO, Entity, Service, Repository, Controller를 새로 만들거나 수정할 때
- 기존 코드 스타일과 다른 구현 방식이 필요해 보일 때
- 주석 또는 Javadoc을 추가하거나 수정할 때

---

### 패키지 / 파일 위치 결정

읽을 문서:

- `docs/aiden-docs/02-project-structure.md`
- `docs/aiden-docs/07-backend-architecture.md`
- `docs/aiden-docs/11-code-map.md`

반드시 읽는 경우:

- 새 파일, 새 패키지, 새 도메인, 새 adapter/client/publisher를 만들 위치를 결정할 때
- 기존 구조에 넣을지 새 구조를 만들지 판단할 때
- `controlpc`, `realtime`, `common.runtime`, `agent`, `domain` 경계를 판단할 때

---

### 실제 코드 탐색 / 기존 구현 확인

읽을 문서:

- `docs/aiden-docs/11-code-map.md`
- `docs/aiden-docs/18-tool-usage-rules.md`

확인할 코드:

- 기존 Controller
- Facade
- Service
- Repository
- Entity
- DTO
- Enum
- Test

새 구조를 만들기보다 기존 패턴 확장을 우선한다.

반드시 읽는 경우:

- 기존 동작을 확장하거나 수정할 때
- 유사 기능의 구현 패턴, 테스트 방식, 예외 처리 방식을 따라야 할 때
- 새 구조를 만들기 전 중복 구현 여부를 확인할 때

---

### 주석 / Javadoc

읽을 문서:

- `docs/aiden-docs/03-comment-convention.md`

반드시 읽는 경우:

- public API, service contract, 복잡한 상태 전이, 외부 연동 경계에 주석을 추가할 때
- 기존 주석을 수정하거나 문서화 수준을 맞출 때

---

### 환경변수 / profile / application.yml

읽을 문서:

- `docs/aiden-docs/04-env-variables.md`
- `docs/aiden-docs/00-tech-stack.md`

반드시 읽는 경우:

- 환경변수 이름, 기본값, secret 처리, profile별 설정을 추가하거나 수정할 때
- Agent, Redis, DB, Control PC, JWT 관련 설정값을 다룰 때

---

### DB / Redis / Entity / Migration

읽을 문서:

- `docs/aiden-docs/05-db-redis-design.md`
- `docs/aiden-docs/06-data-enum.md`
- `docs/aiden-docs/07-backend-architecture.md`

반드시 읽는 경우:

- Entity, Repository, migration, DB column/table을 추가하거나 수정할 때
- Redis key, TTL, runtime state field, cache 갱신 기준을 정할 때
- Mission, Request, Robot, NurseCall, PatientInquiry 상태 저장 위치를 판단할 때

---

### Enum / status / type 값

읽을 문서:

- `docs/aiden-docs/06-data-enum.md`
- `docs/aiden-docs/19-frontend-external-contract.md`

규칙:

- 기존 문서에 없는 enum/status/type 값을 임의로 추가하지 않는다.
- 필요한 값이 없으면 기존 enum과 문서 기준을 먼저 비교한 뒤 수정 근거를 설명한다.
- 내부 상태와 외부 공개 상태는 일치시킬 필요가 없다.
- DB/Redis/도메인/Agent 상태는 각 계층의 비즈니스 로직과 실행 제어 기준으로 유지한다.
- Frontend에는 화면 표시와 사용자 인터랙션에 필요한 외부 공개 enum만 제공한다.
- REST 응답과 WebSocket payload는 내부 enum을 직접 노출하지 않고 `ExternalContractMapper`를 통해 FE 공개 enum으로 변환해 내려준다.

반드시 읽는 경우:

- Agent taskType, intent, actionType, payloadRef, urgency 값을 검증하거나 매핑할 때
- MissionStatus, RequestStatus, RobotStatus, Robot Runtime Status, Control PC taskStatus/errorCode를 분기할 때
- 새 enum 값을 추가해야 할지 기존 값으로 표현 가능한지 판단할 때

---

### Backend service flow / Agent 연동

읽을 문서:

- `docs/aiden-docs/07-backend-architecture.md`
- `docs/aiden-docs/08-api-design.md`
- `docs/aiden-docs/14-spring-action-contract.md`
- `docs/aiden-docs/15-agent-api-contract.md`

핵심 원칙:

- Agent는 판단, 응답 생성, action plan, payload 생성을 담당한다.
- Agent가 반환하는 actionPlan, payload, robotTaskPayload, systemControlPayload 구조를 확인할 때는 `docs/aiden-docs/15-agent-api-contract.md`를 먼저 확인한다.
- Spring Boot는 DB 저장, Redis 갱신, WebSocket 발행, Control PC 호출을 담당한다.
- Agent가 직접 DB, Redis, Control PC를 실행하는 구조를 만들지 않는다.

반드시 읽는 경우:

- AgentPlanClient, AgentPlanResponse, actionPlan, payload, Agent Tool API를 다룰 때
- Spring이 Agent action을 실행하는 순서, 책임, 실패 처리를 변경할 때
- Agent DTO와 내부 도메인/Control PC DTO 사이 매핑을 판단할 때

---

### Control PC / Robot Runtime 연동

읽을 문서:

- `docs/aiden-docs/12-b-runtime-controlpc-check.md`
- `docs/aiden-docs/13-b-runtime-controlpc-implementation-order.md`
- `docs/aiden-docs/14-spring-action-contract.md`
- `docs/aiden-docs/16-controlpc-grpc-contract.md`

필요 시 함께 확인:

- `docs/aiden-docs/05-db-redis-design.md`
- `docs/aiden-docs/06-data-enum.md`
- `docs/aiden-docs/08-api-design.md`

핵심 원칙:

- Control PC 호출 주체는 Spring Boot다.
- Control PC DTO와 Agent DTO를 섞지 않는다.
- 실제 gRPC 구현 전에는 Fake/Stub 구현으로 통합 흐름을 먼저 검증할 수 있다.
- `PICK_AND_DELIVER`, `RETURN_HOME`, `EMERGENCY_STOP` 흐름을 구분한다.

반드시 읽는 경우:

- RobotControlActionExecutor, ControlPcClient, ControlTaskCommand, EmergencyStopCommand를 다룰 때
- `INVOKE_CONTROL_PC`, `robotTaskPayload`, `systemControlPayload`를 Control PC 명령으로 변환할 때
- missionId 획득 기준, active mission 조회, Robot Runtime Status, Control PC event 처리 기준을 판단할 때

---

### REST API / Internal API / WebSocket / gRPC

읽을 문서:

- `docs/aiden-docs/08-api-design.md`
- `docs/aiden-docs/07-backend-architecture.md`
- `docs/aiden-docs/19-frontend-external-contract.md`

Agent API 작업이면 추가로 읽는다.

- `docs/aiden-docs/14-spring-action-contract.md`
- `docs/aiden-docs/15-agent-api-contract.md`

Control PC gRPC 작업이면 추가로 읽는다.

- `docs/aiden-docs/12-b-runtime-controlpc-check.md`
- `docs/aiden-docs/13-b-runtime-controlpc-implementation-order.md`
- `docs/aiden-docs/16-controlpc-grpc-contract.md`

Redis runtime / WebSocket realtime 작업이면 추가로 읽는다.

- `docs/aiden-docs/05-db-redis-design.md`
- `docs/aiden-docs/08-api-design.md`

반드시 읽는 경우:

- REST/Internal API path, request/response DTO, 공통 응답 형태를 추가하거나 변경할 때
- WebSocket topic, event type, event payload를 설계하거나 발행 흐름을 붙일 때
- gRPC method, command/result DTO, event stream payload를 다룰 때

추가 규칙:

- WebSocket `eventType`은 FE가 직접 분기하는 공개 계약이므로 외부 계약 기준 이름으로 정의한다.
- 내부 DB status, Redis runtime status, Agent 상태, Control PC taskStatus는 FE 공개 값과 일치시킬 필요가 없다.
- FE에 노출되는 REST response / WebSocket payload status는 `ExternalContractMapper`를 거쳐 외부 계약으로 변환한다.

---

### 서비스 범위 / MVP 판단 / 안전 정책

읽을 문서:

- `docs/aiden-docs/09-product-scope.md`
- `docs/aiden-docs/07-backend-architecture.md`

규칙:

- 의료 판단, 투약 판단, 직접 치료 행위는 구현 범위에 넣지 않는다.
- 위험 물품, 불확실한 요청, 긴급 요청은 안전 정책을 우선한다.
- MVP 범위를 벗어난 기능은 임의로 확장하지 않는다.

반드시 읽는 경우:

- 의료 판단, 투약, 치료 행위, 위험 물품, 긴급 요청, fallback 정책을 다룰 때
- MVP 범위에 포함되는 기능인지 판단해야 할 때

---

### Test / Build

읽을 문서:

- `docs/aiden-docs/17-test-build-rules.md`
- `docs/aiden-docs/00-tech-stack.md`
- `docs/aiden-docs/18-tool-usage-rules.md`

규칙:

- 변경 범위와 관련된 테스트를 우선 실행한다.
- 전체 테스트는 PR 전 검증 또는 명시 요청 시 실행한다.
- 실패 로그는 전체를 출력하지 말고 실패 테스트명, 원인, 관련 stack trace 중심으로 확인한다.
- 전체 테스트, bootJar, 긴 실패 로그는 RTK를 우선 사용한다.

반드시 읽는 경우:

- 테스트를 추가/수정하거나 어떤 테스트를 실행할지 결정할 때
- Gradle compile/test/bootJar 실패를 분석할 때
- 긴 테스트 로그를 요약하고 실패 원인을 추릴 때

---

### 외부 도구 사용

읽을 문서:

- `docs/aiden-docs/18-tool-usage-rules.md`

기본 규칙:

- 구현 파일을 열기 전에 Serena MCP로 관련 symbol/class/method를 먼저 찾는다.
- DTO, enum, payload처럼 작은 파일은 전체 조회할 수 있다.
- Facade, Service, Executor, Controller, 긴 Test 파일은 가능한 한 필요한 symbol 또는 라인 범위만 조회한다.
- 파일 검색은 `rg`, 파일 탐색은 `fd`, JSON 확인은 `jq`를 우선한다.
- Repomix는 명시적으로 요청받은 구조 분석 작업에서만 사용한다.
- ast-grep은 구조 기반 검색 또는 안전한 일괄 수정이 필요할 때만 사용한다.

#### RTK 사용 강제 기준

긴 출력이 예상되는 명령은 plain command보다 RTK를 우선한다.

RTK를 우선 사용할 명령:

- `rtk git diff`
- `rtk git diff --cached`
- `rtk git diff --stat`
- `rtk git diff --name-only`
- `rtk ./gradlew test`
- `rtk ./gradlew bootJar`
- `rtk docker compose logs backend`
- `rtk docker compose logs nginx`

규칙:

- 긴 출력은 원문 전체를 바로 읽지 않는다.
- RTK 요약으로 변경 요약, 실패 원인, 위험 구간을 먼저 확인한다.
- 필요한 경우에만 원문에서 특정 파일, 라인, 테스트명 중심으로 다시 확인한다.
- `rg` 결과가 길어지면 전체 출력을 계속 읽지 말고 검색어, 경로, 패턴을 더 좁힌다.
- `Get-Content`로 긴 파일 전체를 열지 않는다.
- 긴 파일은 Serena symbol 탐색, `rg`, `Select-String`, `-TotalCount`, `-Skip` 등을 사용해 필요한 범위만 확인한다.
- 짧은 검색은 RTK보다 `rg`, `fd`, `jq`를 우선한다.
- 관련 테스트 하나만 실행하는 경우에는 plain Gradle 명령을 사용할 수 있다.
- plain Gradle 명령의 실패 로그가 길어지면 즉시 RTK로 다시 요약한다.

반드시 읽는 경우:

- 긴 git diff, Gradle log, Docker/CI log를 확인할 때
- 구현 파일을 열기 전 symbol/class/method를 찾아야 할 때
- 대량 검색, 구조 기반 검색, 일괄 수정 도구를 선택할 때

반드시 읽지 않는 경우:

- `docs/aiden-docs/`에 있는 참고 문서를 단순히 읽거나 수정할 때

---

### Git / commit / PR / review

읽을 문서:

- `docs/aiden-docs/10-git-pr-commit-review.md`

규칙:

- commit message, PR/MR 본문, review comment는 프로젝트 컨벤션을 따른다.
- Jira 이슈 번호가 필요한 경우 기존 컨벤션 형식을 따른다.
- git diff가 길어질 경우 RTK로 변경 요약을 먼저 확인한다.
- 사용자가 명시적으로 요청하지 않는 한 git add/commit/push는 실행하지 않는다.

반드시 읽는 경우:

- commit message, PR/MR 설명, review comment를 작성하거나 제안할 때
- git diff, 변경 요약, 리뷰 관점의 위험 요소를 정리할 때

---

## 문서 우선순위

문서끼리 내용이 겹치거나 충돌하면 더 구체적인 문서를 우선한다.

| 주제 | 우선 문서 |
| --- | --- |
| 제품 범위와 안전 경계 | `09-product-scope.md` |
| 기술 스택과 빌드 | `00-tech-stack.md` |
| 코드 스타일 | `01-code-convention.md` |
| 패키지 위치와 레이어 | `02-project-structure.md` |
| 주석 / Javadoc | `03-comment-convention.md` |
| 환경변수와 secret | `04-env-variables.md` |
| DB / Redis 구조 | `05-db-redis-design.md` |
| enum / status / type | `06-data-enum.md` |
| 책임 경계와 서비스 흐름 | `07-backend-architecture.md` |
| API / WebSocket / gRPC 계약 | `08-api-design.md` |
| Git / PR / review | `10-git-pr-commit-review.md` |
| 현재 코드 위치와 구현 색인 | `11-code-map.md` |
| B Runtime / Control PC 현재 상태 | `12-b-runtime-controlpc-check.md` |
| B Runtime / Control PC 구현 순서 | `13-b-runtime-controlpc-implementation-order.md` |
| Spring Action 실행 계약 | `14-spring-action-contract.md` |
| Agent API 계약 | `15-agent-api-contract.md` |
| Control PC gRPC 계약 | `16-controlpc-grpc-contract.md` |
| Test / Build | `17-test-build-rules.md` |
| 외부 도구 사용 | `18-tool-usage-rules.md` |
| FE 외부 공개 계약 | `19-frontend-external-contract.md` |

문서와 실제 코드가 충돌하면 기존 코드를 먼저 확인한다.  
동작 변경이 필요하면 충돌 내용을 설명한 뒤 수정한다.

---

## 코드 수정 전 확인 사항

수정 전에는 다음을 확인한다.

1. 기존 패키지 구조
2. `docs/aiden-docs/11-code-map.md`의 현재 구현 위치
3. 기존 DTO, Entity, Repository, Service, Controller 패턴
4. 이미 존재하는 enum 값
5. 이미 존재하는 API path
6. DB 또는 Redis schema에 이미 정의된 데이터
7. 유사 기능의 테스트 방식
8. 관련 action contract / API contract
9. 외부 도구 사용 규칙

새 구조를 만들기보다 기존 패턴 확장을 우선한다.

---

## 코드 수정 후 확인 사항

수정 후에는 `docs/aiden-docs/17-test-build-rules.md`와 `docs/aiden-docs/18-tool-usage-rules.md` 기준에 따라 검증한다.

기본 순서:

1. 변경 파일 확인

   - `rtk git diff --name-only`
   - `rtk git diff --stat`

2. 변경 내용 요약 확인

   - `rtk git diff`

3. 컴파일 확인

   - `./gradlew compileJava`

4. 관련 테스트 실행

   - `./gradlew test --tests "*관련테스트명*"`

5. 관련 테스트 실패 로그가 길 경우

   - `rtk ./gradlew test --tests "*관련테스트명*"`

6. 전체 검증이 필요한 경우에만 실행

   - `rtk ./gradlew test`
   - `rtk ./gradlew bootJar`

검증 결과를 보고할 때는 전체 로그를 나열하지 않는다.  
아래 항목 중심으로 요약한다.

1. 실행한 명령
2. 성공 / 실패 여부
3. 실패한 테스트 클래스 또는 메서드
4. 첫 번째 root cause
5. 관련 파일
6. 다음에 재실행할 최소 명령

---

## Codex 응답 기준

Codex는 작업 결과를 보고할 때 아래 순서를 따른다.

1. 결론
2. 변경 파일
3. 핵심 변경 사항
4. 검증 결과
5. 남은 위험 또는 TODO

불필요하게 긴 로그, 전체 diff, 전체 파일 내용을 그대로 붙이지 않는다.

긴 출력이 필요한 경우에도 먼저 RTK 요약을 사용하고, 필요한 부분만 발췌한다.