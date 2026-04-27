# CLAUDE.md

## 프로젝트 개요

병실 태블릿에서 환자 요청을 받아, 백엔드에서 해석 후 AI Agent 및 로봇 제어 PC와 연계하여 실제 요청 수행까지 처리하는 시스템.

---

## 기술 스택

| 구분 | 기술 |
|------|------|
| Language | Java 21 |
| Framework | Spring Boot 4 |
| Persistence | JPA |
| Database | PostgreSQL 16 |
| Cache | Redis 7.4 |
| AI 연동 | 내부 HTTP API (Spring Boot → AI Agent 직접 호출) |

---

## 패키지 구조

```
com.example.project
├─ common
│  ├─ config
│  ├─ exception
│  ├─ response
│  └─ util
│
├─ domain
│  └─ {도메인명}
│     ├─ controller
│     ├─ facade
│     ├─ service
│     ├─ repository
│     ├─ entity
│     ├─ converter
│     └─ dto
│        ├─ request
│        └─ response
│
└─ ProjectApplication.java
```

---

## 아키텍처 원칙

### 계층별 역할 (엄격히 준수)

- **Controller** — 요청 수신 → Facade/Service 호출 → 응답 반환만. 로직 없음.
- **Facade** — 여러 Service를 조합해 하나의 유즈케이스 흐름을 완성. 단일 Service만 필요한 경우 Facade 생략 가능.
- **Service** — 단일 도메인 비즈니스 로직만. 다른 도메인 Service를 직접 호출하지 않음.
- **Converter** — DTO ↔ Entity 변환 전담. Service나 Controller 내부에서 변환 로직 작성 금지.
- **Entity** — 생성은 반드시 내부 Factory Method(`create(...)`)로만. 외부에서 `new` 직접 호출 금지.

### 요청 흐름

```
Controller → Facade → Service → Repository
                 ↓
            Converter (Entity ↔ DTO 변환)
                 ↓
           Controller (응답 반환)
```

### 코드 예시 (패턴 준수)

**Entity — Factory Method 필수**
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

    private User(String email, String name) {
        this.email = email;
        this.name = name;
    }

    public static User create(String email, String name) {
        return new User(email, name);
    }
}
```

**Converter**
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

**Facade**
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

**Controller**
```java
@PostMapping
public ResponseEntity<UserResponse> createUser(@RequestBody UserCreateRequest request) {
    return ResponseEntity.ok(userFacade.createUser(request));
}
```

---

## JavaDoc 주석 규칙

**작성 위치**: `service` 계층의 `interface` 내 `public` 메서드에만 작성.

```java
/**
 * 회원 정보를 조회합니다.
 *
 * @param userId 조회할 회원 ID
 * @return 회원 상세 정보
 */
UserResponse getUser(Long userId);

/**
 * 주문 상태를 변경합니다.
 *
 * @param orderId 상태를 변경할 주문 ID
 * @param status 변경할 주문 상태
 * @throws OrderNotFoundException 주문이 존재하지 않는 경우
 */
void changeStatus(Long orderId, OrderStatus status);
```

- 설명: `~합니다` 형태 한 줄 요약
- `@param`: 이름 반복 말고 의미 기술
- `@return`: void면 생략
- `@throws`: 호출자가 알아야 할 예외만, 전부 나열 금지
- **구현 클래스, Controller, Facade, Entity에는 JavaDoc 작성 금지**

---

## 코드 컨벤션 (네이버 캠퍼스 핵데이 v1.2.0)

### 네이밍

| 대상 | 규칙 | 예시 |
|------|------|------|
| 패키지 | 전부 소문자 | `com.example.apigateway` |
| 클래스/인터페이스 | UpperCamelCase | `AccessToken`, `UserService` |
| 메서드 | lowerCamelCase (동사 시작) | `createUser()`, `findById()` |
| 변수 | lowerCamelCase | `accessToken`, `userId` |
| 상수 | UPPER_SNAKE_CASE | `MAX_LIMIT`, `DEFAULT_STATUS` |
| 테스트 클래스 | 클래스명 + `Test` | `UserServiceTest` |

- 한국어 발음 영어 변환 금지 (`moohyungJasan` ❌ → `intangibleAssets` ✅)
- 임시 변수(루프 인덱스) 외 1글자 변수명 금지

### 들여쓰기 & 중괄호

- **하드탭** 사용, 탭 크기 스페이스 4개
- 중괄호 **K&R 스타일**
- `else`, `catch`, `finally`, `while` → 닫는 `}` 와 같은 줄
- 조건문/반복문 한 줄이어도 **중괄호 필수**

```java
// ✅
if (exp == null) {
    return false;
}

// ❌
if (exp == null) return false;
```

### 공백 & 줄바꿈

- 한 줄 최대 **120자**
- 제어문 키워드(`if`, `for`, `while`)와 `(` 사이 **공백 O**
- 메서드명과 `(` 사이 **공백 X**
- 한 줄에 하나의 선언문, 하나의 변수
- 배열 대괄호: `String[] names` ✅ / `String names[]` ❌
- long 리터럴: 대문자 `L` (`54423234211L` ✅)

### 파일 공통

- 인코딩: **UTF-8**
- 줄바꿈: **LF** (CRLF 금지)
- 파일 마지막 줄 새줄 문자 삽입

---

## 절대 하지 말 것

- Entity를 외부에서 `new`로 직접 생성 — Factory Method 사용
- Controller에 비즈니스 로직 작성
- Service에서 다른 도메인 Service 직접 호출 — Facade 경유
- Converter 없이 Service/Controller 내부에서 DTO ↔ Entity 변환
- service interface 외 JavaDoc 작성
- 한국어 발음 그대로 영어 변수명 사용
- `long` 값에 소문자 `l` 사용


# Git Commit Convention

## Required: Use Unicode Gitmoji

**IMPORTANT**: Always use Unicode emoji characters (✨, ♻️, 🐛, etc.), NOT text codes (`:sparkles:`, `:recycle:`, `:bug:`).

### Gitmoji Reference Table

| **Emoji** | **Type** | **When to Use**                                 |
| --- | --- |-------------------------------------------------|
| 🎉 | init | Begin a project (initial commit)                |
| ✨ | feat | Introduce new features                          |
| ♻️ | refactor | Refactor code                                   |
| 🔥 | remove | Remove code or files                            |
| 🐛 | fix | Fix a bug                                       |
| ✅ | test | Add or update tests                             |
| 📝 | docs | Add or update documentation                     |
| ➕ | deps | Add a dependency                                |
| ➖ | deps | Remove a dependegㅏncy                           |
| 🔧 | config | Add or update configuration files               |
| ⏪ | revert | Revert changes                                  |
| 🚚 | rename | Move or rename resources (files, paths, routes) |
| 💡 | comment | Add or update comments in source code           |

## Commit Message Format

```
<gitmoji> <type>: <subject>

<body>

Ref: #<jira-ticket>
```

### Structure Requirements

- **Line 1**: `<gitmoji> <type>: <subject>` (max 50 characters)
- **Line 2**: Empty line
- **Line 3+**: Body (bullet points with `-`)
- **Last section**: `Ref. #<ticket-number>` (separated by empty line)

## Examples

### Initial Commit Example

```
🎉 init: Spring Boot 애플리케이션 초기 설정

- Spring Boot 3.x 프로젝트 생성
- 기본 의존성 및 디렉토리 구조 설정
- application.yml 기본 설정 추가

Ref: #S14P11A704-1
```

### Backend Example

```
♻️ refactor: Spring AI 호환성 업데이트

- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 로그 제거 및 메시지 포맷 개선

Ref: #S14P11A704-32
```

### Frontend Example

```
💡 style: 버튼 컴포넌트 스타일 수정

- Primary 버튼 hover 상태 색상 변경
- 버튼 패딩 및 border-radius 통일

Ref: #S14P11A704-45
```

## Subject Line Rules

### ✅ CORRECT Examples

```
🎉 init: Spring Boot 애플리케이션 초기 설정
✨ feat: 사용자 인증 추가
♻️ refactor: Spring AI 호환성 업데이트
🐛 fix: 로그인 리다이렉트 오류 해결
📝 docs: API 문서 업데이트
```

### ❌ INCORRECT Examples

```
✨ feat: 사용자 인증 추가.              // ❌ No period at end
✨ Feat: 사용자 인증 추가               // ❌ Type must be lowercase
✨ feat: 사용자 인증을 추가한다          // ❌ Use imperative mood (명령형), not verb endings
✨ feat: 사용자 인증을 추가했습니다       // ❌ Use imperative mood, not past tense
```

### Subject Line Requirements

1. **Max 50 characters** (한글 기준 약 25자 이내)
2. **Start with gitmoji** (Unicode character, not text)
3. **Type in lowercase** (feat, fix, refactor, etc.)
4. **Use imperative mood** (명령형): "추가" not "추가한다" or "추가했다"
5. **No period** at the end (마침표 금지)
6. **Write in Korean** (subject and body)

## Body Rules

### Format

- Use `-` (dash) to list changes
- Each bullet point on a new line
- Focus on **WHY** and **WHAT** changed
- Be specific and concise

### ✅ CORRECT Example

```
- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 디버그 로그 제거
- 에러 메시지 포맷 개선
```

### ❌ INCORRECT Example

```
뭔가 업데이트하고 고침                   // ❌ Too vague
- 의존성 업데이트.                      // ❌ No period at end of bullets
- 로그를 제거했습니다                    // ❌ Use imperative mood, not past tense
```

## JIRA Ticket Rules

### ✅ CORRECT Format

```
Ref: #S14P11A704-32
Ref: #S14P11A704-32, #S14P11A704-45
```

### ❌ INCORRECT Format

```
Ref. #S14P11A704-32             // ❌ Use colon, not period
Ref S14P11A704-32               // ❌ Missing : and # symbol
#S14P11A704-32                  // ❌ Missing "Ref:" prefix
S14P11A704-32                   // ❌ Missing both "Ref:" and #
```

### Requirements

- **Must start with** `Ref: #`
- **Separate multiple tickets** with `, #`
- **Include accurate** JIRA issue number
- **Add empty line** before this section

## Quick Checklist

Before committing, verify:

- [ ] Unicode gitmoji used (not text code)
- [ ] Type is lowercase
- [ ] Subject is zㅓㅁ그under 50 characters
- [ ] Subject uses imperative mood
- [ ] No period at end of subject
- [ ] Empty line after subject
- [ ] Body uses `-` for bullet points
- [ ] JIRA ticket format: `Ref: #TICKET-NUMBER`
- [ ] Empty line before JIRA ticket reference