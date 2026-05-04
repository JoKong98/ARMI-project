# Backend Codex 작업 지침

## 적용 범위

이 지침은 `Backend/` 디렉터리에만 적용한다.

명시적으로 요청받지 않은 한 `Backend/` 바깥 파일은 수정하지 않는다.

다음 영역은 수정하지 않는다.

- Infra
- Frontend
- AI Agent
- Control PC
- `CLAUDE.md`
- `.claude/`

`CLAUDE.md`와 `.claude/`는 별도 팀 워크플로우용 파일이다.

관련 문서를 확인하지 않고 새 API path, DB table, Redis key, enum 값을 만들지 않는다.

secret, token, password, private key, 실제 운영 credential을 코드/문서/로그에 작성하지 않는다.

---

## 항상 먼저 읽을 문서

Backend 코드를 작성하거나 수정하기 전에는 기본적으로 아래 문서를 먼저 확인한다.

1. `.codex.local/00-tech-stack.md`
2. `.codex.local/01-code-convention.md`
3. `.codex.local/02-project-structure.md`
4. `.codex.local/11-code-map.md`
5. `.codex.local/07-backend-architecture.md`

작업이 문서 작성, PR 작성, 단순 질의처럼 코드 수정이 아닌 경우에는 해당 작업에 필요한 라우팅 문서만 읽어도 된다.

---

## 문서 라우팅

### 기술 스택 / 의존성 / 빌드 설정

읽을 문서:

- `.codex.local/00-tech-stack.md`
- `.codex.local/04-env-variables.md`

### 코드 작성 규칙

읽을 문서:

- `.codex.local/01-code-convention.md`
- `.codex.local/02-project-structure.md`

### 패키지 / 파일 위치 결정

읽을 문서:

- `.codex.local/02-project-structure.md`
- `.codex.local/11-code-map.md`
- `.codex.local/07-backend-architecture.md`

### 실제 코드 탐색 / 기존 구현 확인

읽을 문서:

- `.codex.local/11-code-map.md`
- 해당 도메인의 기존 Controller, Facade, Service, Repository, Entity, DTO

### 주석 / Javadoc

읽을 문서:

- `.codex.local/03-comment-convention.md`

### 환경변수 / profile / application.yml

읽을 문서:

- `.codex.local/04-env-variables.md`
- `.codex.local/00-tech-stack.md`

### DB / Redis / Entity / Migration

읽을 문서:

- `.codex.local/05-db-redis-design.md`
- `.codex.local/06-data-enum.md`
- `.codex.local/07-backend-architecture.md`

### Enum / status / type 값

읽을 문서:

- `.codex.local/06-data-enum.md`

### Backend service flow / Agent 연동 / Control PC 연동

읽을 문서:

- `.codex.local/07-backend-architecture.md`
- `.codex.local/08-api-design.md`

Control PC, Redis runtime, WebSocket realtime 연동 작업이면 추가로 읽는다.

- `.codex.local/12-b-runtime-controlpc-check.md`
- `.codex.local/13-b-runtime-controlpc-implementation-order.md`
- `.codex.local/14-spring-action-contract.md`
- `.codex.local/15-agent-api-contract.md`
- `.codex.local/16-controlpc-grpc-contract.md`

### REST API / Internal API / WebSocket / gRPC

읽을 문서:

- `.codex.local/08-api-design.md`
- `.codex.local/07-backend-architecture.md`

WebSocket realtime, Redis runtime store, Control PC gRPC/protobuf 구현 작업이면 추가로 읽는다.

- `.codex.local/12-b-runtime-controlpc-check.md`
- `.codex.local/13-b-runtime-controlpc-implementation-order.md`
- `.codex.local/14-spring-action-contract.md`
- `.codex.local/15-agent-api-contract.md`
- `.codex.local/16-controlpc-grpc-contract.md`

### 서비스 범위 / MVP 판단 / 안전 정책

읽을 문서:

- `.codex.local/09-product-scope.md`
- `.codex.local/07-backend-architecture.md`

### Git / commit / PR / review

읽을 문서:

- `.codex.local/10-git-pr-review.md`

---

## 문서 우선순위

문서끼리 내용이 겹치거나 충돌하면 더 구체적인 문서를 우선한다.

- 제품 범위와 안전 경계: `09-product-scope.md`
- 기술 스택과 빌드: `00-tech-stack.md`
- 코드 스타일: `01-code-convention.md`
- 패키지 위치와 레이어: `02-project-structure.md`
- 주석/Javadoc: `03-comment-convention.md`
- 환경변수와 secret: `04-env-variables.md`
- DB/Redis 구조: `05-db-redis-design.md`
- enum/status/type: `06-data-enum.md`
- 책임 경계와 서비스 흐름: `07-backend-architecture.md`
- API/WebSocket/gRPC 계약: `08-api-design.md`
- Git/PR/review: `10-git-pr-review.md`
- 현재 코드 위치와 구현 색인: `11-code-map.md`
- B Runtime / Control PC 현재 상태 점검: `12-b-runtime-controlpc-check.md`
- B Runtime / Control PC 구현 순서: `13-b-runtime-controlpc-implementation-order.md`

문서와 실제 코드가 충돌하면 기존 코드를 먼저 확인한다. 동작 변경이 필요하면 충돌 내용을 설명한 뒤 수정한다.

---

## 코드 수정 전 확인 사항

수정 전에는 다음을 확인한다.

1. 기존 패키지 구조
2. `.codex.local/11-code-map.md`의 현재 구현 위치
3. 기존 DTO, Entity, Repository, Service, Controller 패턴
4. 이미 존재하는 enum 값
5. 이미 존재하는 API path
6. DB 또는 Redis schema에 이미 정의된 데이터
7. 유사 기능의 테스트 방식

새 구조를 만들기보다 기존 패턴 확장을 우선한다.

---

## 코드 수정 후 확인 사항

수정 후 가능한 범위에서 아래를 실행한다.

```bash
./gradlew test
./gradlew bootJar
```

Windows PowerShell에서는 아래 명령을 사용한다.

```powershell
.\gradlew.bat test
.\gradlew.bat bootJar
```

테스트나 빌드를 실행하지 못한 경우 마지막 응답에 이유를 명시한다.
