# Commit Rules

Use this file as the source of truth for Infra commit message policy in this repository.

## Status
- Current status: active
- Owner: team
- Last updated: 2026-04-29

## Message Format
```text
<gitmoji> <type>: <subject>

<body>
```

## Allowed Types
- `feat`: 새 기능
- `refact`: 코드 리팩토링
- `remove`: 코드, 파일, 의존성 제거
- `fix`: 버그 수정
- `test`: 테스트 추가 또는 수정
- `docs`: 문서 추가 또는 수정
- `add`: 의존성 추가
- `config`: 구성 파일 추가 또는 수정
- `revert`: 변경 내용 되돌리기
- `move`: 리소스 이동 또는 이름 변경
- `comment`: 주석 추가 또는 수정

## Gitmoji Mapping
- `feat`
- `refact`
- `🔥 remove`
- `🐛 fix`
- `test`
- `📝 docs`
- `add`
- `🔧 config`
- `revert`
- `🚚 move`
- `💡 comment`

Use Unicode emoji when an emoji is part of the type convention.

## Jira / Issue Linkage
- Jira 이슈 번호는 Git hook가 자동으로 추가합니다.
- Commit message 본문에 Jira 라인을 수동으로 작성하지 않습니다.
- Hook 동작이 비활성화된 예외 상황에서만 별도 팀 기준을 확인합니다.

## Language / Tone
- Subject와 body는 한국어 기준으로 작성합니다.
- Type은 소문자로 시작합니다.
- Subject는 명령형 현재시제로 작성합니다.
- Subject 끝에 마침표를 붙이지 않습니다.

## Scope Rules
- 하나의 commit은 하나의 의도를 담도록 유지합니다.
- Infra 규칙 문서이므로, Infra 변경 중심 commit 작성 시 이 규칙을 우선 적용합니다.

## Length Rules
- Subject는 50자 이내로 작성합니다.
- 한글 기준으로는 약 25자 안팎을 권장합니다.

## Subject Rules
- 형식: `<gitmoji> <type>: <subject>`
- `type` 첫 글자는 대문자로 쓰지 않습니다.
- Subject에는 마침표를 쓰지 않습니다.
- Subject는 짧고 명확하게 변경 목적을 드러내야 합니다.

Good:

```text
refact: Spring AI 호환성 업데이트
```

Bad:

```text
refactor: Spring AI 호환성 업데이트한다
refactor: Spring AI 호환성 업데이트.
```

## Body Rules
- 각 항목은 `-` 로 구분합니다.
- 왜 변경했는지와 무엇을 변경했는지를 함께 드러냅니다.
- 변경 이유를 먼저 이해할 수 있도록 작성합니다.

Example:

```text
- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 로그 제거 및 메시지 포맷 개선
```

## Approved Example
```text
refact: Spring AI 호환성 업데이트

- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 로그 제거 및 메시지 포맷 개선
```
