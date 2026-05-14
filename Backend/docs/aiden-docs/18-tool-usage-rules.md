# External Tool Usage Rules

## 기본 원칙
- 외부 도구는 내부 문서를 대체하지 않는다.
- 내부 문서가 구현 기준이고, 외부 도구는 탐색, 출력, 검증 보조 수단이다.
- 문서와 구현 파일은 필요한 범위만 확인한다. 전체 읽기는 마지막 수단이다.
- 매 작업 시작 시 문서 전체를 순회하지 않는다. 작업 유형에 맞는 문서만 검색해서 필요한 섹션만 본다.

## RTK
- Backend 작업 환경에서는 RTK가 설치되어 있다고 전제한다.
- 긴 출력이 예상되면 plain command 대신 `rtk` prefix를 붙여 실행한다.
- 특히 `git diff`, `git diff --cached`, `./gradlew test`, `./gradlew bootJar`, `docker compose logs`는 RTK 우선 대상이다.
- 전체 로그를 그대로 읽지 않는다.
- 먼저 요약 출력으로 원인과 흐름을 파악한다.
- RTK는 긴 출력의 요약과 원인 파악을 위한 도구이며, 테스트와 빌드 실행 여부는 `docs/aiden-docs/17-test-build-rules.md` 기준을 따른다.

권장:
- `rtk git status`
- `rtk git diff`
- `rtk git diff --stat`
- `rtk git diff --name-only`
- `rtk git diff --cached`
- `rtk git diff --cached --stat`
- `rtk ./gradlew test`
- `rtk ./gradlew bootJar`
- `rtk docker ps`
- `rtk docker compose logs backend`

금지:
- 긴 로그 전체를 바로 읽기
- 큰 `git diff`를 요약 없이 바로 읽기
- 전체 `docker logs`를 필터 없이 바로 읽기
- `git diff` 전체를 습관적으로 먼저 실행하기

## Serena MCP
- Java/Spring 구현 파일을 직접 열기 전에 class, method, reference 등 관련 symbol 기반 탐색을 우선한다.
- 기본 순서는 `get_symbols_overview` → `find_symbol` → `find_referencing_symbols`다.
- 먼저 파일의 class/method 목록을 보고, 필요한 method body 또는 reference만 읽는다.
- 새 클래스를 만들기 전에 기존 interface, service, DTO, enum 존재 여부를 먼저 확인한다.
- Spring layer 책임을 먼저 확인한 뒤 수정한다.
- Agent DTO와 Control PC DTO를 직접 섞지 않는다.
- 긴 파일은 전체 조회보다 Serena symbol 단위 확인을 우선한다.
- `rg`는 키워드/패턴 위치를 좁히는 용도로 사용하고, Java 코드 구조 판단은 Serena symbol 기준으로 한다.

우선 대상 예시:
- `AgentPlanClient.java`
- `AgentHealthClient.java`
- `ControlPcTaskEventProcessor.java`
- `GrpcControlBridgeService.java`
- `AgentAuditLogger.java`
- `SensitiveLogMasker.java`

## Repomix
- 매 작업마다 사용하지 않는다.
- 큰 구조 분석, 초기 구조 파악, 대형 리팩터링 계획, 아키텍처 리뷰 때만 사용한다.
- build, `.gradle`, generated, log, env 파일은 제외한다.
- Repomix 결과물은 분석용으로만 사용하고 커밋하지 않는다.

## ast-grep / rg / fd / jq
- 텍스트 검색은 `rg`를 우선한다.
- 파일 탐색은 `fd`를 우선한다.
- JSON 확인은 `jq`를 사용한다.
- Java 구조 기반 검색과 치환은 `ast-grep`를 사용한다.

## 문서 / 파일 조회 규칙
- 문서는 `Get-Content` 전체 조회보다 `rg`, `Select-String`, `-TotalCount`, `-Skip`을 우선 사용한다.
- 먼저 키워드로 관련 섹션을 좁힌 뒤 필요한 범위만 읽는다.
- 작은 DTO, enum, payload 파일은 전체 조회할 수 있다.
- Facade, Service, Executor, Controller, 긴 Test 파일은 symbol 또는 라인 범위 단위로 확인한다.
- 긴 Java 클래스나 설정 파일은 전체 조회하지 않는다. 변경 범위, 키워드 위치, symbol 구조를 먼저 좁힌다.

예시:
- `rg "WebSocket|RealtimePublisher|session" docs/aiden-docs AGENTS.md`
- `Get-Content docs\\aiden-docs\\08-api-design.md | Select-String -Pattern "CONFIRMATION_REQUIRED|/topic/tablets" -Context 4,8`
- `Get-Content src\\...\\SomeFile.java | Select-Object -Skip 120 -First 40`

## 리뷰 탐색 순서

1. `rtk git diff --name-only` 또는 `git diff --name-only`
2. `rtk git diff --stat` 또는 `git diff --stat`
3. `rg`로 관련 키워드와 위험 패턴 위치 확인
4. Serena `get_symbols_overview`
5. Serena `find_symbol`
6. 필요한 경우 Serena `find_referencing_symbols`
7. 긴 diff, 로그, 테스트 출력은 `rtk`로 요약

리뷰 결과는 아래 순서로 정리한다.

1. 결론
2. 위험도 높은 문제
3. 수정 권장 사항
4. 테스트 필요 항목
5. 커밋 가능 여부

## 세션 운영 규칙
- 기능 1개가 끝나면 새 세션 시작을 우선 고려한다.
- 테스트 실패를 2~3번 반복했으면 현재 상태를 요약하고 새 세션으로 넘기는 것을 고려한다.
- 긴 로그, 문서, diff가 누적되어 컨텍스트가 커지면 다음 작업은 새 세션에서 시작한다.
- 새 세션에는 아래만 짧게 넘긴다.
  - 브랜치
  - 목표
  - 변경한 파일
  - 통과한 테스트
  - 실패한 테스트
  - 남은 작업

## Monitoring Safety Rules

- 사용자가 명시적으로 요청하지 않으면 `docker compose up`, `restart`, `down`을 실행하지 않는다.
- `.env.dev`의 실제 값은 출력하지 않는다.
- 누락된 monitoring env key는 key 이름만 보고한다.
- 긴 Gradle, Docker, diff 출력은 `rtk` 요약을 우선 사용한다.
- Agent full request/response logging은 `AgentAuditLogger`와 `SensitiveLogMasker`를 거쳐야 한다.
- metric label에는 `patientId`, `sessionId`, `requestId`, `missionId`를 추가하지 않는다.

Monitoring / Infra / Backend metric / logging 변경 리뷰에서는 아래를 확인한다.

- secret, token, password, webhook 실제 값 노출 여부
- actuator/prometheus 외부 노출 여부
- Grafana, Prometheus, Loki, Alloy 서비스가 외부 포트로 직접 노출되는지
- metric label cardinality가 과도하지 않은지
- Agent raw response/request가 로그에 그대로 남지 않는지
- Control PC task/event metric이 실제 호출 경로에 연결되어 있는지
- test, application-dev, application-prod 설정 차이가 의도된 것인지
