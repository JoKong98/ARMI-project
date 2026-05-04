# External Tool Usage Rules

## 기본 원칙
- 외부 도구는 내부 문서를 대체하지 않는다.
- 내부 문서는 구현 기준이고, 외부 도구는 탐색/출력/검색 보조 도구다.

## RTK
- Backend 작업 환경에서는 RTK가 설치되어 있다고 전제한다.
- git status, git diff, test log, docker output은 가능한 RTK를 우선 사용한다.
- 전체 로그를 그대로 읽지 않는다.
- 먼저 요약 출력으로 원인을 파악한다.
- RTK는 긴 출력의 요약과 원인 파악을 위한 도구이며, 테스트/빌드 실행 여부는 `docs/codex/17-test-build-rules.md` 기준을 따른다.

권장:
- rtk git status
- rtk git diff --stat
- rtk git diff --name-only
- rtk docker ps
- rtk ./gradlew test

금지:
- 긴 로그 전체 cat
- 전체 git diff 바로 읽기
- docker logs 전체 출력 바로 읽기

## Serena MCP
- 구현 파일을 직접 열기 전에 class/method/reference 등 관련 symbol 기반 탐색을 우선한다.
- 새 클래스를 만들기 전에 기존 interface, service, DTO, enum이 있는지 확인한다.
- Spring layer 책임을 확인한 뒤 수정한다.
- Agent DTO와 Control PC DTO를 섞지 않는다.

## Repomix
- 매 작업마다 사용하지 않는다.
- 큰 구조 분석, 초기 구조 파악, 큰 리팩터링 계획, 아키텍처 리뷰 때만 사용한다.
- build, .gradle, generated, log, env 파일은 제외한다.
- Repomix 결과물은 분석용으로만 사용하고 커밋하지 않는다.

## ast-grep / rg / fd / jq
- 텍스트 검색은 rg를 우선한다.
- 파일 탐색은 fd를 우선한다.
- JSON 확인은 jq를 사용한다.
- Java 구조 기반 검색/치환은 ast-grep을 사용한다.
