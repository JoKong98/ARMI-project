# Project Structure

## Purpose

이 문서는 Backend 패키지 구조, 레이어별 책임, 파일 위치 규칙을 정리한다.

Codex, Gemini는 새 파일이나 새 패키지를 만들기 전에 이 문서를 확인한다.

## Read When

- 새 Controller, Service, Repository, Entity, DTO를 만들 때
- 새 도메인 패키지를 만들 때
- 기존 파일 위치를 옮기거나 책임을 분리할 때
- 외부 연동 client, config, util 위치를 결정할 때

## Base Package

현재 Backend base package는 `com.armi.project`다.

```text
com.armi.project
```

## Directory Layout

현재 기본 구조는 `common`, `domain`, `agent`로 나뉜다.

`realtime`, `controlpc`는 문서상 목표 구조에 포함되지만 현재 코드에는 아직 없다. 해당 기능을 구현할 때 새 top-level package로 추가한다.

```text
com.armi.project
├── common
│   ├── config
│   ├── exception
│   ├── response
│   ├── runtime
│   ├── security
│   └── util
│
├── domain
│   ├── bedstation
│   ├── chatmessage
│   ├── mission
│   ├── nursecall
│   ├── patient
│   ├── patientinquiry
│   ├── prohibiteditem
│   ├── request
│   ├── robot
│   ├── robotactionlog
│   ├── session
│   ├── staff
│   └── tablet
│
├── agent
│   ├── client
│   ├── config
│   ├── controller
│   ├── dto
│   ├── exception
│   └── service
│
├── realtime                 # 구현 예정
│   ├── event
│   ├── publisher
│   └── websocket
│
└── controlpc                # 구현 예정
    ├── grpc
    ├── client
    ├── dto
    └── mapper
```

새 도메인은 `domain/{domainName}` 아래에 만든다.

도메인 내부 기본 하위 패키지:

- `controller`
- `facade`
- `service`
- `repository`
- `entity`
- `converter`
- `dto/request`
- `dto/response`

## Placement Rules

- 전역 설정, 공통 예외, 공통 응답, 보안, 공통 util은 `common` 아래에 둔다.
- 도메인별 HTTP endpoint는 `domain/{domain}/controller`에 둔다.
- 도메인 비즈니스 로직은 `domain/{domain}/service`에 둔다.
- 복합 use case 조율은 `domain/{domain}/facade`에 둔다.
- DB 접근은 `domain/{domain}/repository`에 둔다.
- JPA Entity는 `domain/{domain}/entity`에 둔다.
- DTO와 Entity 변환은 `domain/{domain}/converter`에 둔다.
- 요청 DTO는 `domain/{domain}/dto/request`에 둔다.
- 응답 DTO는 `domain/{domain}/dto/response`에 둔다.
- Agent client, config, controller, DTO, service, exception은 `agent` 아래에 둔다.
- Agent action plan router와 executor를 추가할 때도 `agent` 아래에 둔다.
- Redis/runtime 상태 모델과 store interface는 현재 `common/runtime` 아래에 둔다.
- Redis 구현체를 추가할 때는 `common/runtime` 아래 구현 패키지를 만들거나, 기존 구조와 충돌하지 않는 범위에서 위치를 먼저 합의한다.
- WebSocket event DTO/enum 계약은 `common.websocket` 아래에 두고, publisher/STOMP 설정은 `realtime` 아래에 둔다.
- Control PC gRPC client, proto/generated 연동, mapper는 `controlpc` 아래에 둔다.
- 새 파일을 만들기 전에 같은 도메인 또는 유사 도메인의 기존 파일 위치와 이름을 먼저 확인한다.

## DTO / Model Split

REST API DTO, WebSocket event DTO, 내부 서비스 model은 억지로 하나로 합치지 않는다.

기본 분리:

```text
api dto             -> REST Request/Response DTO
common.websocket    -> WebSocket event contract DTO/enum
common.runtime.model -> Redis/runtime state model
domain model        -> 내부 command/result model
```

공유해야 하는 것은 DTO class가 아니라 enum과 내부 command/result model이다.

## Layer Responsibility

기본 원칙:

> 각 클래스는 자기 책임만 가지도록 만든다.

### Controller

Controller는 HTTP 요청을 받고, 필요한 객체를 전달한 뒤, 응답을 반환하는 역할만 담당한다.

Controller 책임:

- 요청값 수신
- 요청 DTO 검증
- Facade 또는 Service 호출
- 응답 반환

Controller는 최대한 얇게 유지한다. 비즈니스 로직, Entity 조립, 복잡한 분기 처리를 Controller에 두지 않는다.

예시:

```java
@PostMapping
public ResponseEntity<UserResponse> createUser(@RequestBody UserCreateRequest request) {
	return ResponseEntity.ok(userFacade.createUser(request));
}
```

### Service

Service는 도메인 중심 비즈니스 로직을 담당한다.

Service 책임 예시:

- 회원 생성
- 주문 상태 변경
- 재고 차감
- 특정 조건 검증

Service는 하나의 도메인 책임에 집중한다. 여러 도메인의 Service를 조합해 하나의 사용자 시나리오를 만드는 흐름은 Facade에서 담당한다.

### Facade

Facade는 복합적인 use case 흐름을 조율한다.

Facade는 여러 Service를 조합해서 하나의 사용자 시나리오를 완성하는 계층이다. Controller에서 여러 Service 호출을 직접 조합하지 않는다.

Facade가 담당하는 흐름 예시:

- 회원 생성
- 프로필 초기화
- 권한 부여
- 알림 발송

예시:

```java
@Component
@RequiredArgsConstructor
public class UserFacade {

	private final UserService userService;
	private final UserConverter userConverter;

	public UserResponse createUser(UserCreateRequest request) {
		User user = userService.create(request);
		return userConverter.toResponse(user);
	}
}
```

### Converter

DTO와 Entity 간 변환은 Converter에서 담당한다.

Service나 Controller 내부에 DTO-Entity 변환 로직을 흩어놓지 않는다.

예시:

```java
@Component
public class UserConverter {

	public User toEntity(UserCreateRequest request) {
		return User.create(request.email(), request.name());
	}

	public UserResponse toResponse(User user) {
		return new UserResponse(user.getId(), user.getEmail(), user.getName());
	}
}
```

### Entity

Entity는 외부에서 무분별하게 생성하지 않고, Entity 내부의 factory method를 통해 생성한다.

예시:

```java
@Entity
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class User {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Long id;

	private String email;
	private String name;
	private String status;

	private User(String email, String name, String status) {
		this.email = email;
		this.name = name;
		this.status = status;
	}

	public static User create(String email, String name) {
		return new User(email, name, "ACTIVE");
	}
}
```

## Recommended Request Flow

기본 요청 흐름:

1. Controller가 요청을 받는다.
2. Facade가 전체 흐름을 조율한다.
3. Service가 도메인 로직을 수행한다.
4. Converter가 응답 DTO로 변환한다.
5. Controller가 결과를 반환한다.

```text
Controller -> Facade -> Service -> Repository
                  |
                  v
              Converter
                  |
                  v
            Response DTO
```

## Do Not

- 기존 도메인에 들어갈 수 있는 코드를 새 도메인으로 분리하지 않는다.
- 공통 코드와 도메인 코드를 섞지 않는다.
- Controller에서 Entity를 직접 응답으로 반환하지 않는다.
- Controller에서 비즈니스 로직을 작성하지 않는다.
- Controller에서 여러 Service를 직접 조합하지 않는다.
- Service 또는 Controller 내부에 DTO-Entity 변환 로직을 작성하지 않는다.
- Entity를 외부에서 `new`로 직접 생성하지 않는다.
