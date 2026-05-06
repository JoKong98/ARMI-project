# Tech Stack

## Purpose

이 문서는 Backend에서 사용하는 기술 스택, 빌드 도구, 런타임 기준을 정리한다.

Codex, Gemini는 의존성 추가, 설정 변경, 빌드 오류 수정 전에 이 문서를 확인한다.

## Read When

- Java, Spring Boot, Gradle 설정을 수정할 때
- PostgreSQL, Redis, WebSocket, gRPC 관련 의존성을 추가하거나 수정할 때
- 빌드 오류, 런타임 버전 충돌, dependency conflict를 해결할 때
- `build.gradle.kts`, `settings.gradle.kts`, Gradle wrapper 관련 파일을 수정할 때

## Current Stack

- Language: Java 21
- Framework: Spring Boot 3.4.4
- Persistence: JPA
- Database: PostgreSQL 16
- Cache / Runtime State: Redis 7.4
- AI Integration: internal HTTP API
- Realtime: WebSocket dependency present, STOMP publisher structure pending
- Robot / Control PC Integration: gRPC planned, dependency not added yet
- Build: Gradle Kotlin DSL

## Stack Decision Table

| 구분 | 기술 | 선택 방향 |
| --- | --- | --- |
| Language | Java 21 | Spring 생태계 호환성과 LTS 안정성을 우선한다. |
| Framework | Spring Boot 3.4.4 | 현재 코드 기준 버전이다. 임의로 Spring Boot 4로 올리지 않는다. |
| Persistence | JPA | 생산성과 개발 편의성을 우선한 데이터 접근 방식으로 사용한다. |
| Database | PostgreSQL 16 | 정형 데이터와 JSON 기반 이벤트/로그 데이터를 함께 다룬다. |
| Cache | Redis 7.4 | 세션, 상태, 캐싱 등 빠른 조회와 일시적 데이터 관리에 사용한다. |
| AI Integration | Internal HTTP API | Spring Boot가 AI Agent를 직접 호출해 의도 분석과 응답 결과를 수신한다. |
| Realtime | WebSocket | dependency는 존재한다. STOMP 설정과 publisher는 구현 대상이다. |
| RPC | gRPC | Spring Boot와 Control PC 사이의 로봇 작업 요청 및 상태 이벤트 연동에 사용할 예정이다. |
| Build | Gradle Kotlin DSL | `build.gradle.kts`, `settings.gradle.kts`를 사용한다. |

## Java 21

Java 21은 LTS 안정성과 Spring 생태계 호환성을 기준으로 선택한다.

본 프로젝트는 병실 태블릿에서 환자 요청을 받고, Backend에서 요청을 저장/해석한 뒤 AI Agent와 Control PC를 연동하여 실제 요청 수행까지 이어지는 구조다. 이 과정에서 요청 접수, 상태 변경, AI 처리, 로봇 제어 신호 전달, 결과 회신 등 I/O 중심 작업이 동시에 발생할 수 있다.

Java 21 선택 이유:

- LTS 기반 안정성을 확보한다.
- Spring Boot 3.4.4 및 주요 라이브러리와의 호환성을 우선한다.
- Virtual Thread를 활용할 수 있어 다수의 I/O 작업 처리에 유리하다.
- 최신 기능 실험보다 MVP 단계의 운영 및 개발 리스크 최소화를 우선한다.

## Spring Boot 3.4.4

Spring Boot 3.4.4는 현재 Backend 애플리케이션의 중심 프레임워크다.

Backend는 병실 태블릿, AI Agent, Control PC, DB, Redis, WebSocket 흐름을 연결하는 중심 서버 역할을 한다. 따라서 API 서버, 요청 관리, 상태 관리, 캐시 연동, 예외 처리, 데이터 접근 계층을 일관된 방식으로 구성해야 한다.

Spring Boot 3.4.4 기준:

- Java 21 기반 개발과 정합성이 좋다.
- REST API, 내부 API, WebSocket, JPA, Redis, gRPC 연동을 표준화하기 쉽다.
- MVP 이후 병동 수 확대나 제어 대상 증가에도 구조를 확장하기 좋다.
- Spring Boot 중심 오케스트레이션 구조를 유지하기 쉽다.
- 현재 `build.gradle.kts`에 고정된 버전이므로 문서 확인 없이 Spring Boot 4로 올리지 않는다.

## JPA

데이터 접근 기술은 JPA를 기본으로 사용한다.

JPA 선택 이유:

- Entity와 Repository 중심으로 기본 CRUD 및 조회 로직을 빠르게 작성할 수 있다.
- 환자 요청, 병실 정보, 태블릿 매핑, 로봇 상태, 요청 이력 등 주요 개념을 도메인 모델로 관리하기 좋다.
- 프로젝트 초기 개발 속도와 생산성을 확보할 수 있다.

JPA 사용 보완 원칙:

- 복잡한 조회를 무리하게 Entity graph로 해결하지 않는다.
- 필요한 경우 DTO 조회, 명시적 query, query tuning을 우선 고려한다.
- 성능 이슈가 발생하는 구간은 N+1, fetch join, projection, index를 함께 검토한다.

## PostgreSQL 16

PostgreSQL 16은 주 데이터베이스로 사용한다.

PostgreSQL 선택 이유:

- 환자 요청, 병실 정보, 태블릿 매핑, 로봇 작업 이력, 사용자 계정 등 관계형 데이터를 안정적으로 저장한다.
- 요청 원문, AI 해석 결과, 로봇 상태 스냅샷, 외부 응답 원본 등 반정형 데이터를 JSON 계열 타입으로 다룰 수 있다.
- 운영 데이터와 로그성/이벤트성 데이터를 함께 관리하기 좋다.

## Redis 7.4

Redis 7.4는 캐싱, 세션성 상태, 실시간 상태 저장에 사용한다.

Redis 사용 목적:

- 반복 조회 데이터 캐싱
- 요청/미션/세션 등 단기 runtime state 관리
- DB 부하 완화
- 향후 분산 락, rate limit, 일시적 상태 관리 확장

Redis 사용 원칙:

- Redis는 영구 저장소가 아니다.
- 영속 데이터는 PostgreSQL에 저장한다.
- Redis key, TTL, value shape는 `docs/aiden-docs/05-db-redis-design.md`를 따른다.

## Internal HTTP API for AI Agent

Spring Boot와 AI Agent 사이의 통신은 내부 HTTP API로 처리한다.

AI Agent는 의도 분류, 응답 생성, 로봇 명령 데이터 생성 등 판단 결과를 반환한다. 실제 DB 저장, Redis 갱신, WebSocket 발행, Control PC 호출은 Spring Boot가 담당한다.

내부 HTTP API 선택 이유:

- MVP 단계에서 구조가 단순하다.
- 큐, 컨슈머, 메시지 스키마, 재시도 정책을 별도로 관리하지 않아도 된다.
- Spring Boot 중심 오케스트레이션을 유지할 수 있다.
- AI Agent timeout 또는 실패를 Spring Boot에서 request/mission 상태로 반영하기 쉽다.

향후 병원 수 증가, AI Worker 수평 확장, 요청량 급증이 발생하면 메시지 브로커 도입을 다시 검토한다.

## Dependency Rules

- 기존 의존성으로 해결할 수 있는지 먼저 확인한다.
- 새 dependency를 추가하기 전에 `build.gradle.kts`의 기존 starter, BOM, plugin 구성을 확인한다.
- Spring Boot 3.4.4와 Java 21 호환성을 확인하지 않은 라이브러리는 추가하지 않는다.
- DB, Redis, WebSocket, gRPC, Agent 연동 의존성은 관련 문서를 함께 확인한다.
- 단순 유틸성 편의를 위해 무거운 라이브러리를 추가하지 않는다.
- dependency 변경 후 가능한 범위에서 빌드와 테스트를 실행한다.

현재 의존성 상태:

- JPA, PostgreSQL, Flyway, Redis, Security, WebSocket dependency는 존재한다.
- gRPC/protobuf dependency는 아직 없다. Control PC 연동 작업 시 Kotlin DSL 기준으로 추가한다.

## Build Rules

기본 검증 명령:

```bash
./gradlew test
./gradlew bootJar
```

Windows PowerShell:

```powershell
.\gradlew.bat test
.\gradlew.bat bootJar
```

빌드 오류를 수정할 때는 다음 순서로 확인한다.

1. Java version과 `JAVA_HOME`
2. Gradle wrapper 사용 여부
3. Spring Boot / dependency version 충돌
4. profile 또는 environment variable 누락
5. test fixture 또는 external service dependency

## Do Not

- 검증 없이 주요 프레임워크 버전을 변경하지 않는다.
- 기존 의존성으로 해결 가능한 작업에 새 라이브러리를 추가하지 않는다.
- 빌드 설정 변경 시 영향 범위를 설명 없이 넓히지 않는다.
- AI Agent 연동을 메시지 브로커 기반으로 임의 변경하지 않는다.
- Redis를 영구 저장소처럼 사용하는 구조를 만들지 않는다.
- Java/Spring/Gradle 주요 버전을 문서 확인 없이 올리거나 내리지 않는다.
