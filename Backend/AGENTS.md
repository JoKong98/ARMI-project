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

관련 문서를 확인하지 않고 새 API path, DB table, Redis key, enum 값을 만들지 않는다.

secret, token, password, private key, 실제 운영 credential을 코드/문서/로그에 작성하지 않는다.

## 핵심 원칙

- `AGENTS.md`는 라우터로만 사용한다. 세부 구현 규칙은 `docs/aiden-docs/*.md`에서 확인한다.
- 문서를 통째로 읽지 않는다. 먼저 `rg`, `Select-String`, `-TotalCount`, `-Skip`으로 필요한 섹션만 확인한다.
- Java/Spring 구현 파일을 열기 전에는 Serena MCP로 관련 symbol/class/method/reference를 먼저 찾는다.
- 긴 diff, 테스트 로그, 빌드 로그는 원문보다 `rtk` 요약을 먼저 사용한다.
- 새 구조를 만들기보다 기존 패턴 확장을 우선한다.
- 커밋 메시지, PR 본문, 리뷰 코멘트 작업은 `docs/aiden-docs/10-git-pr-commit-review.md` 기준을 먼저 확인한다.

## 작업 시작 절차

1. 작업 대상이 `Backend/` 내부인지 확인한다.
2. `docs/aiden-docs/11-code-map.md`에서 관련 패키지 위치만 먼저 찾는다.
3. `docs/aiden-docs/18-tool-usage-rules.md` 기준으로 탐색/출력 범위를 최소화한다.
4. 작업 유형에 맞는 문서만 검색해서 필요한 구간만 확인한다.
5. 구현 전 기존 DTO, Entity, Repository, Service, Controller, Enum, Test의 유사 패턴을 먼저 확인한다.

코드 수정이 아닌 문서 작성, PR 작성, 단순 질의는 필요한 라우팅 문서만 확인한다.

## Write Action Safety Rule

사용자가 명시적으로 요청하지 않는 한 아래 명령은 실행하지 않는다.

- `git add`
- `git commit`
- `git reset`
- `git restore`
- `git checkout`
- `git switch`
- `git rebase`
- `git merge`
- `git stash`

사용자가 `계획`, `분석`, `정리`, `커밋 메시지 작성`, `PR 작성`, `리뷰`를 요청한 경우에는 read-only 명령만 사용한다.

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

Windows PowerShell 환경에서는 `&&`를 사용하지 않는다.

## 작업 유형별 참조 문서

| 작업 유형 | 우선 확인 문서 |
| --- | --- |
| 기술 스택 / 의존성 / 빌드 | `00-tech-stack.md`, `04-env-variables.md`, `17-test-build-rules.md` |
| 코드 스타일 / 주석 | `01-code-convention.md`, `02-project-structure.md`, `03-comment-convention.md` |
| 패키지 위치 / 구조 판단 | `02-project-structure.md`, `07-backend-architecture.md`, `11-code-map.md` |
| DB / Redis / Entity / Migration | `05-db-redis-design.md`, `06-data-enum.md`, `07-backend-architecture.md` |
| Enum / status / type | `06-data-enum.md`, `19-frontend-external-contract.md` |
| REST / Internal API / WebSocket | `08-api-design.md`, `07-backend-architecture.md`, `19-frontend-external-contract.md` |
| Agent 연동 / actionPlan / payload | `07-backend-architecture.md`, `14-spring-action-contract.md`, `15-agent-api-contract.md` |
| Control PC / Robot Runtime | `12-b-runtime-controlpc-check.md`, `13-b-runtime-controlpc-implementation-order.md`, `14-spring-action-contract.md`, `16-controlpc-grpc-contract.md` |
| 제품 범위 / 안전 정책 | `09-product-scope.md`, `07-backend-architecture.md` |
| 테스트 / 빌드 | `17-test-build-rules.md`, `18-tool-usage-rules.md` |
| Git / commit / PR / review | `10-git-pr-commit-review.md` |

## 중요 규칙

### Enum / status / type

- 기존 문서와 코드에 없는 enum/status/type 값을 임의로 추가하지 않는다.
- REST 응답과 WebSocket payload는 내부 enum을 직접 노출하지 않고 외부 계약 기준으로 변환한다.

### Agent / Control PC 책임 경계

- Agent는 판단, 응답 생성, action plan, payload 생성을 담당한다.
- Spring Boot는 DB 저장, Redis 갱신, WebSocket 발행, Control PC 호출을 담당한다.
- Control PC 호출 주체는 Spring Boot다.
- Agent DTO와 Control PC DTO를 직접 섞지 않는다.

### 서비스 범위 / 안전 정책

- 의료 판단, 투약 판단, 직접 치료 행위는 구현 범위에 넣지 않는다.
- 위험 물품, 불확실한 요청, 긴급 요청은 안전 정책을 우선한다.
- MVP 범위를 벗어난 기능은 임의로 확장하지 않는다.

## 토큰 절약 규칙

- `AGENTS.md`, `GEMINI.md`, `docs/aiden-docs/*.md`를 매 작업마다 통째로 읽지 않는다.
- 문서는 검색 후 필요한 섹션만 본다.
- 긴 Java/Spring 파일은 `Get-Content` 전체 조회 대신 Serena symbol 탐색을 우선한다.
- Serena 기본 순서는 `get_symbols_overview` → `find_symbol` → `find_referencing_symbols`다.
- `rg`는 키워드/패턴 위치 확인에 사용하고, Java 코드 구조 판단은 Serena symbol 기준으로 한다.
- 문서, 설정, 짧은 DTO/enum/payload 파일은 `rg`, `Select-String`, `-TotalCount`, `-Skip`으로 필요한 범위만 본다.
- `git diff` 전체 출력, 긴 테스트 로그, Docker 로그 원문을 바로 읽지 않는다.
- 먼저 `rtk` 요약으로 파일 목록, 변경 통계, 실패 원인만 확인하고 필요한 부분만 다시 본다.
- 기능 1개 완료, 실패 로그 반복, 컨텍스트 과다 사용 시 새 세션 시작을 우선 고려한다.

## 리뷰 기본 절차

1. `rtk git diff --name-only` 또는 `git diff --name-only`로 변경 범위를 먼저 확인한다.
2. `rtk git diff --stat` 또는 `git diff --stat`으로 변경 규모를 확인한다.
3. `rg`로 위험 키워드와 관련 호출 위치를 좁힌다.
4. Java/Spring 코드는 Serena로 class/method/reference 구조를 확인한다.
5. 긴 diff, 로그, 테스트 출력은 `rtk`로 요약하고 필요한 부분만 다시 확인한다.
6. 리뷰 결과는 결론, 위험도 높은 문제, 수정 권장 사항, 테스트 필요 항목, 커밋 가능 여부 순서로 정리한다.

Monitoring / Infra / Backend metric / logging 변경 리뷰에서는 특히 아래를 확인한다.

- secret, token, password, webhook 실제 값 노출 여부
- actuator/prometheus 외부 노출 여부
- Grafana, Prometheus, Loki, Alloy 서비스가 외부 포트로 직접 노출되는지
- metric label cardinality가 과도하지 않은지
- Agent raw response/request가 로그에 그대로 남지 않는지
- Control PC task/event metric이 실제 호출 경로에 연결되어 있는지
- test, application-dev, application-prod 설정 차이가 의도된 것인지

## 코드 수정 전 확인 사항

1. 기존 패키지 구조
2. `11-code-map.md`의 현재 구현 위치
3. 기존 DTO, Entity, Repository, Service, Controller 패턴
4. 이미 존재하는 enum 값
5. 이미 존재하는 API path
6. DB 또는 Redis schema에 이미 정의된 데이터
7. 유사 기능의 테스트 방식
8. 관련 action contract / API contract
9. `18-tool-usage-rules.md`의 탐색 규칙

## 코드 수정 후 기본 검증 순서

1. `rtk git diff --name-only`
2. `rtk git diff --stat`
3. `rtk git diff`
4. `./gradlew compileJava`
5. `./gradlew test --tests "*관련테스트명*"`
6. 로그가 길면 `rtk ./gradlew test --tests "*관련테스트명*"`
7. 전체 검증이 필요한 경우에만 `rtk ./gradlew test`, `rtk ./gradlew bootJar`

검증 결과 보고 시에는 아래만 요약한다.

1. 실행한 명령
2. 성공 / 실패 여부
3. 실패한 테스트 클래스 또는 메서드
4. 첫 번째 root cause
5. 관련 파일
6. 다음 재실행 최소 명령

## Codex 응답 기준

작업 결과는 아래 순서로 보고한다.

1. 결론
2. 변경 파일
3. 핵심 변경 사항
4. 검증 결과
5. 남은 위험 또는 TODO

불필요하게 긴 로그, 전체 diff, 전체 파일 내용을 그대로 붙이지 않는다.
