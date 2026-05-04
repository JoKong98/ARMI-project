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
| `docs/codex/*.md` | Backend 구현 규칙, 계약, 설계 문서 |

---

## 항상 먼저 읽을 문서

Backend 코드를 작성하거나 수정하기 전에는 기본적으로 아래 문서를 먼저 확인한다.

1. `docs/codex/00-tech-stack.md`
2. `docs/codex/01-code-convention.md`
3. `docs/codex/02-project-structure.md`
4. `docs/codex/07-backend-architecture.md`
5. `docs/codex/11-code-map.md`
6. `docs/codex/18-tool-usage-rules.md`

작업이 문서 작성, PR 작성, 단순 질의처럼 코드 수정이 아닌 경우에는 해당 작업에 필요한 라우팅 문서만 읽어도 된다.

---

## 문서 라우팅

### 기술 스택 / 의존성 / 빌드 설정

읽을 문서:

- `docs/codex/00-tech-stack.md`
- `docs/codex/04-env-variables.md`
- `docs/codex/17-test-build-rules.md`

---

### 코드 작성 규칙

읽을 문서:

- `docs/codex/01-code-convention.md`
- `docs/codex/02-project-structure.md`
- `docs/codex/03-comment-convention.md`

---

### 패키지 / 파일 위치 결정

읽을 문서:

- `docs/codex/02-project-structure.md`
- `docs/codex/07-backend-architecture.md`
- `docs/codex/11-code-map.md`

---

### 실제 코드 탐색 / 기존 구현 확인

읽을 문서:

- `docs/codex/11-code-map.md`
- `docs/codex/18-tool-usage-rules.md`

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

---

### 주석 / Javadoc

읽을 문서:

- `docs/codex/03-comment-convention.md`

---

### 환경변수 / profile / application.yml

읽을 문서:

- `docs/codex/04-env-variables.md`
- `docs/codex/00-tech-stack.md`

---

### DB / Redis / Entity / Migration

읽을 문서:

- `docs/codex/05-db-redis-design.md`
- `docs/codex/06-data-enum.md`
- `docs/codex/07-backend-architecture.md`

---

### Enum / status / type 값

읽을 문서:

- `docs/codex/06-data-enum.md`

규칙:

- 기존 문서에 없는 enum/status/type 값을 임의로 추가하지 않는다.
- 필요한 값이 없으면 기존 enum과 문서 기준을 먼저 비교한 뒤 수정 근거를 설명한다.

---

### Backend service flow / Agent 연동

읽을 문서:

- `docs/codex/07-backend-architecture.md`
- `docs/codex/08-api-design.md`
- `docs/codex/14-spring-action-contract.md`
- `docs/codex/15-agent-api-contract.md`

핵심 원칙:

- Agent는 판단, 응답 생성, action plan, payload 생성을 담당한다.
- Spring Boot는 DB 저장, Redis 갱신, WebSocket 발행, Control PC 호출을 담당한다.
- Agent가 직접 DB, Redis, Control PC를 실행하는 구조를 만들지 않는다.

---

### Control PC / Robot Runtime 연동

읽을 문서:

- `docs/codex/12-b-runtime-controlpc-check.md`
- `docs/codex/13-b-runtime-controlpc-implementation-order.md`
- `docs/codex/14-spring-action-contract.md`
- `docs/codex/16-controlpc-grpc-contract.md`

필요 시 함께 확인:

- `docs/codex/05-db-redis-design.md`
- `docs/codex/06-data-enum.md`
- `docs/codex/08-api-design.md`

핵심 원칙:

- Control PC 호출 주체는 Spring Boot다.
- Control PC DTO와 Agent DTO를 섞지 않는다.
- 실제 gRPC 구현 전에는 Fake/Stub 구현으로 통합 흐름을 먼저 검증할 수 있다.
- `PICK_AND_DELIVER`, `RETURN_HOME`, `EMERGENCY_STOP` 흐름을 구분한다.

---

### REST API / Internal API / WebSocket / gRPC

읽을 문서:

- `docs/codex/08-api-design.md`
- `docs/codex/07-backend-architecture.md`

Agent API 작업이면 추가로 읽는다.

- `docs/codex/14-spring-action-contract.md`
- `docs/codex/15-agent-api-contract.md`

Control PC gRPC 작업이면 추가로 읽는다.

- `docs/codex/12-b-runtime-controlpc-check.md`
- `docs/codex/13-b-runtime-controlpc-implementation-order.md`
- `docs/codex/16-controlpc-grpc-contract.md`

Redis runtime / WebSocket realtime 작업이면 추가로 읽는다.

- `docs/codex/05-db-redis-design.md`
- `docs/codex/08-api-design.md`

---

### 서비스 범위 / MVP 판단 / 안전 정책

읽을 문서:

- `docs/codex/09-product-scope.md`
- `docs/codex/07-backend-architecture.md`

규칙:

- 의료 판단, 투약 판단, 직접 치료 행위는 구현 범위에 넣지 않는다.
- 위험 물품, 불확실한 요청, 긴급 요청은 안전 정책을 우선한다.
- MVP 범위를 벗어난 기능은 임의로 확장하지 않는다.

---

### Test / Build

읽을 문서:

- `docs/codex/17-test-build-rules.md`
- `docs/codex/00-tech-stack.md`

규칙:

- 변경 범위와 관련된 테스트를 우선 실행한다.
- 전체 테스트는 PR 전 검증 또는 명시 요청 시 실행한다.
- 실패 로그는 전체를 출력하지 말고 실패 테스트명, 원인, 관련 stack trace 중심으로 확인한다.

---

### 외부 도구 사용

읽을 문서:

- `docs/codex/18-tool-usage-rules.md`

규칙:

- 구현 파일을 열기 전에 Serena MCP로 관련 symbol/class/method를 먼저 찾는다.
- `git diff`, test log, docker output처럼 긴 출력은 RTK 사용을 우선한다.
- 파일 검색은 `rg`, 파일 탐색은 `fd`, JSON 확인은 `jq`를 우선한다.
- Repomix는 명시적으로 요청받은 구조 분석 작업에서만 사용한다.
- ast-grep은 구조 기반 검색 또는 안전한 일괄 수정이 필요할 때만 사용한다.

---

### Git / commit / PR / review

읽을 문서:

- `docs/codex/10-git-pr-review.md`

규칙:

- commit message, PR/MR 본문, review comment는 프로젝트 컨벤션을 따른다.
- Jira 이슈 번호가 필요한 경우 기존 컨벤션 형식을 따른다.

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
| Git / PR / review | `10-git-pr-review.md` |
| 현재 코드 위치와 구현 색인 | `11-code-map.md` |
| B Runtime / Control PC 현재 상태 | `12-b-runtime-controlpc-check.md` |
| B Runtime / Control PC 구현 순서 | `13-b-runtime-controlpc-implementation-order.md` |
| Spring Action 실행 계약 | `14-spring-action-contract.md` |
| Agent API 계약 | `15-agent-api-contract.md` |
| Control PC gRPC 계약 | `16-controlpc-grpc-contract.md` |
| Test / Build | `17-test-build-rules.md` |
| 외부 도구 사용 | `18-tool-usage-rules.md` |

문서와 실제 코드가 충돌하면 기존 코드를 먼저 확인한다.  
동작 변경이 필요하면 충돌 내용을 설명한 뒤 수정한다.

---

## 코드 수정 전 확인 사항

수정 전에는 다음을 확인한다.

1. 기존 패키지 구조
2. `docs/codex/11-code-map.md`의 현재 구현 위치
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

수정 후 가능한 범위에서 아래를 실행한다.

```bash
./gradlew test
./gradlew bootJar