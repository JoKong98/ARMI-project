# Comment Convention

## Purpose

이 문서는 주석과 Javadoc 작성 기준을 정리한다.

Codex, Gemini는 주석을 추가하거나 수정할 때 이 문서를 확인한다.

## Read When

- Javadoc을 작성하거나 수정할 때
- 복잡한 비즈니스 로직에 설명을 추가할 때
- 기존 주석을 정리할 때
- 코드 리뷰에서 주석 관련 피드백을 반영할 때

## Javadoc Rules

기본 원칙:

> 외부에서 이 메서드를 사용하는 사람이 알아야 할 정보만 interface에 남긴다.

Javadoc은 아래 범위에만 작성한다.

- `service` 계층의 interface
- interface 내부의 public 메서드

구현 클래스, Controller, Facade, Entity, DTO에는 기본적으로 Javadoc을 작성하지 않는다.

## Javadoc Format

기본적으로 JavaDoc 스타일을 사용한다.

구성:

- 한 줄 설명
- 필요 시 `@param`
- 필요 시 `@return`
- 정말 필요할 때만 `@throws`

예시:

```java
/**
 * 회원을 생성합니다.
 *
 * @param request 회원 생성 요청 정보
 * @return 생성된 회원 정보
 */
UserResponse createUser(UserCreateRequest request);
```

## Description Rules

- 문장은 한 줄 요약 중심으로 작성한다.
- 가능하면 `~합니다` 형태로 통일한다.
- 구현 세부사항보다 호출자가 알아야 할 동작을 설명한다.

예시:

- 주문을 생성합니다.
- 회원 정보를 조회합니다.
- 게시글 상태를 변경합니다.

## `@param` Rules

- 파라미터가 무엇인지 짧게 설명한다.
- 파라미터 이름을 반복하기보다 의미를 적는다.

예시:

```java
@param userId 조회할 회원 ID
@param request 수정 요청 정보
```

## `@return` Rules

- 반환값이 무엇인지 짧게 적는다.
- `void`인 경우 생략한다.

예시:

```java
@return 회원 상세 정보
@return 생성된 주문 정보
```

## `@throws` Rules

- 호출자가 알아야 할 주요 예외만 작성한다.
- 모든 예외를 다 나열하지 않는다.

예시:

```java
@throws UserNotFoundException 존재하지 않는 회원인 경우
@throws InvalidOrderStatusException 변경할 수 없는 주문 상태인 경우
```

## Recommended Examples

```java
/**
 * 회원 정보를 조회합니다.
 *
 * @param userId 조회할 회원 ID
 * @return 회원 상세 정보
 */
UserResponse getUser(Long userId);
```

```java
/**
 * 회원을 생성합니다.
 *
 * @param request 회원 생성 요청 정보
 * @return 생성된 회원 정보
 */
UserResponse createUser(UserCreateRequest request);
```

```java
/**
 * 주문 상태를 변경합니다.
 *
 * @param orderId 상태를 변경할 주문 ID
 * @param status 변경할 주문 상태
 * @throws OrderNotFoundException 주문이 존재하지 않는 경우
 */
void changeStatus(Long orderId, OrderStatus status);
```

## Inline Comment Rules

- 인라인/블록 주석은 코드만으로 의도를 파악하기 어려운 경우에만 작성한다.
- 복잡한 비즈니스 제약, 외부 연동의 특수한 이유, 임시 우회가 필요한 경우에는 짧게 이유를 남긴다.
- 코드가 이미 드러내는 동작을 설명하는 주석은 작성하지 않는다.

## Do Not

- 코드가 이미 설명하는 내용을 주석으로 반복하지 않는다.
- 오래된 주석을 남겨 실제 코드와 충돌하게 하지 않는다.
- 임시 설명, 개인 메모, 불확실한 추측을 주석으로 남기지 않는다.
- service interface public 메서드 외부에 습관적으로 Javadoc을 추가하지 않는다.
- `@throws`에 내부 구현 예외를 모두 나열하지 않는다.
