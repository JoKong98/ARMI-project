# Code Convention

## Purpose

이 문서는 Backend Java/Spring 코드 작성 규칙을 정리한다.

Codex, Gemini 는 모든 코드 작성 전에 이 문서를 기본 규칙으로 확인한다.

## Read When

- Java 코드를 새로 작성하거나 수정할 때
- DTO, Entity, Service, Repository, Controller를 만들 때
- 메서드명, 클래스명, 패키지명, 필드명을 정할 때
- 기존 구현 패턴과 새 코드 스타일을 맞출 때

## Base Convention

Backend Java 코드 스타일은 네이버 캠퍼스 핵데이 Java 코딩 컨벤션 v1.2.0을 기준으로 맞춘다.

공식 문서:

- https://naver.github.io/hackday-conventions-java/

이 문서는 자주 실수하거나 Codex, Gemini 가 흔들리기 쉬운 규칙을 우선 정리한다.

## Naming Rules

| 대상 | 규칙 | 예시 |
| --- | --- | --- |
| 패키지 | 전부 소문자, 언더스코어/대문자 금지 | `com.mento.apigateway` |
| 클래스/인터페이스 | UpperCamelCase, 명사 중심 | `AccessToken`, `RowMapper` |
| 메서드 | lowerCamelCase, 동사/전치사로 시작 | `renderHtml()`, `toString()` |
| 변수 | lowerCamelCase | `accessToken`, `authorized` |
| 상수 | UPPER_SNAKE_CASE, `static final` | `MAX_LIMIT`, `POSTAL_CODE` |
| 테스트 클래스 | 테스트 대상 클래스명 + `Test` | `WatcherTest` |

추가 규칙:

- 한국어 발음을 영어로 옮긴 이름을 사용하지 않는다.
  - Bad: `moohyungJasan`
  - Good: `intangibleAssets`
- 반복문 인덱스 등 짧은 생명주기의 임시 변수를 제외하고 1글자 이름을 사용하지 않는다.

## Indentation and Braces

- 하드탭을 사용한다. 스페이스로 들여쓰기하지 않는다.
- 탭 크기는 스페이스 4개 기준으로 본다.
- 중괄호는 K&R 스타일을 사용한다.
- `else`, `catch`, `finally`, `while`은 닫는 중괄호 `}`와 같은 줄에 작성한다.
- 조건문/반복문이 한 줄이어도 중괄호를 반드시 사용한다.

Good:

```java
public class SearchConditionParser {
	public boolean isValidExpression(String exp) {
		if (exp == null) {
			return false;
		}
		return true;
	}
}
```

Good:

```java
if (line.startsWith(WARNING_PREFIX)) {
	return LogPattern.WARN;
} else if (line.startsWith(DANGER_PREFIX)) {
	return LogPattern.DANGER;
} else {
	return LogPattern.NORMAL;
}
```

Bad:

```java
if (exp == null) return false;
```

Good:

```java
if (exp == null) {
	return false;
}
```

## Line Breaks and Spaces

- 한 줄 최대 너비는 120자다.
- `package`, `import` 선언은 줄바꿈 없이 한 줄로 작성한다.
- 줄바꿈 후에는 최소 1단계 추가 들여쓰기를 적용한다.
- 줄바꿈 허용 위치:
  - `extends`, `implements`, `throws` 선언 후
  - `(` 후
  - `,` 후
  - `.` 전
  - 연산자 전
- 제어문 키워드(`if`, `for`, `while` 등)와 `(` 사이에는 공백을 넣는다.
- 메서드명과 `(` 사이에는 공백을 넣지 않는다.

Good:

```java
if (maxLine > LIMITED) {
	assertNotNull(original);
}
```

## Declarations and Imports

- 소스 파일 하나에는 탑레벨 클래스 하나만 둔다.
- 일반 import에는 wildcard(`*`)를 사용하지 않는다.
- wildcard import는 static import에만 허용한다.
- 한 줄에는 하나의 문장만 작성한다.
- 하나의 선언문에는 하나의 변수만 선언한다.
- 배열 대괄호는 타입 뒤에 둔다.
  - Good: `String[] names`
  - Bad: `String names[]`
- `long` 리터럴에는 대문자 `L`을 붙인다.
  - Good: `54423234211L`
  - Bad: `54423234211l`

Import 순서:

1. static imports
2. `java.`
3. `javax.`
4. `org.`
5. `net.`
6. `com.*` except 8-10
7. 기타 패키지
8. `com.nhncorp.`
9. `com.navercorp.`
10. `com.naver.`

각 그룹 사이에는 빈 줄을 넣고, 같은 그룹 안에서는 알파벳순으로 정렬한다.

## File Rules

- 인코딩은 UTF-8을 사용한다.
- 새줄 문자는 LF를 사용한다. CRLF를 섞지 않는다.
- 파일 마지막에는 새줄 문자를 넣는다.
- `.editorconfig`가 있으면 프로젝트 루트 기준 설정을 따른다.

## Layer Rules

- 새 코드를 작성하기 전에 기존 Controller, Service, Repository, DTO, Entity 패턴을 먼저 확인한다.
- 레이어별 상세 책임과 파일 위치는 `docs/aiden-docs/02-project-structure.md`와 `docs/aiden-docs/07-backend-architecture.md`를 따른다.
- 기존 코드와 문서가 충돌하면 기존 코드를 먼저 확인하고, 충돌 내용을 보고한 뒤 변경한다.

## DTO Rules

- DTO suffix, validation annotation, response shape는 기존 코드 패턴을 우선 따른다.
- API DTO와 외부 연동 DTO를 섞지 않는다.
- Entity를 API response로 직접 반환하지 않는다.

## Entity Rules

- Entity 작성 방식은 기존 도메인 Entity 패턴을 따른다.
- 의미 없는 setter를 남발하지 않는다.
- 연관관계, cascade, fetch 전략은 기존 패턴과 DB 설계를 확인한 뒤 작성한다.

## Transaction Rules

- Transaction boundary는 Service 계층을 우선한다.
- 조회 전용 메서드는 기존 코드 기준에 맞춰 `readOnly = true` 적용 여부를 판단한다.
- 외부 API/gRPC 호출과 DB transaction 경계는 신중히 분리한다.

## Formatter and Linter

사용 기준:

| 도구 | 설정 | 비고 |
| --- | --- | --- |
| IntelliJ Formatter | `naver-intellij-formatter.xml` | 들여쓰기, 공백, 줄바꿈 자동 적용 |
| CheckStyle | `naver-checkstyle-rules.xml` | Checkstyle 8.24 이상 필요 |
| SonarQube | 정적 분석 | 코드 품질 전반 검사 |

Codex, Gemini는 formatter/checkstyle 설정 파일이 프로젝트에 있으면 해당 설정을 우선 따른다.

IDE 설정 절차나 이미지 설명은 코드 작성 규칙에 직접 필요하지 않으므로 이 문서에는 유지하지 않는다.

## Do Not

- 기존 패턴 확인 없이 새 스타일을 도입하지 않는다.
- 임의 패키지, 임의 suffix, 임의 response shape를 만들지 않는다.
- 문서나 기존 코드에 없는 enum/status/type 값을 코드에 직접 쓰지 않는다.
- 스페이스 기반 들여쓰기를 새 Java 코드에 도입하지 않는다.
- 한 줄 조건문/반복문에서 중괄호를 생략하지 않는다.
- 일반 import에 wildcard를 사용하지 않는다.
- 한국어 발음을 그대로 영어 변수명으로 만들지 않는다.
