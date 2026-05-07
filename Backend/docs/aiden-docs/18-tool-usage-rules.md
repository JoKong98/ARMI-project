# External Tool Usage Rules

## 기본 원칙
- 외부 도구는 내부 문서를 대체하지 않는다.
- 내부 문서가 구현 기준이고, 외부 도구는 탐색, 출력, 검증 보조 수단이다.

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

## Serena MCP
- 구현 파일을 직접 열기 전에 class, method, reference 등 관련 symbol 기반 탐색을 우선한다.
- 새 클래스를 만들기 전에 기존 interface, service, DTO, enum 존재 여부를 먼저 확인한다.
- Spring layer 책임을 먼저 확인한 뒤 수정한다.
- Agent DTO와 Control PC DTO를 직접 섞지 않는다.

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
