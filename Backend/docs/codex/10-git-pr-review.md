# Git / PR / Review

## Purpose

이 문서는 Backend 작업의 commit message, PR template, review comment 기준을 정리한다.

Codex는 commit message, PR 설명, Jira 연결, review comment 작성을 요청받았을 때 이 문서를 확인한다.

## Read When

- commit message를 작성할 때
- PR/MR 설명을 작성하거나 정리할 때
- Jira ticket을 commit 또는 PR에 연결할 때
- 코드 리뷰 comment를 작성할 때
- review severity를 P1/P2/P3로 분류할 때

## Commit Convention

형식:

```text
<gitmoji> <type>: <subject>

<body>

Ref. #<jira-ticket>
```

예시:

```text
♻️ refactor: Spring AI 호환성 업데이트

- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 로그 제거 및 메시지 포맷 개선

Ref. #S14P11A704-32
```

## Gitmoji / Type

| 이모지 | type | 설명 |
| --- | --- | --- |
| ✨ | `feat` | 새 기능 |
| ♻️ | `refact` | 코드 리팩토링 |
|  | `remove` | 코드/파일 삭제 |
|  | `fix` | 버그 수정 |
| ✅ | `test` | 테스트 추가/수정 |
|  | `docs` | 문서 추가/수정 |
| ➕ | `add` | 의존성 추가 |
| ➖ | `remove` | 의존성 제거 |
|  | `config` | 구성 파일 추가/삭제 |
| ⏪ | `revert` | 변경 내용 되돌리기 |
|  | `move` | 리소스 이동, 이름 변경 |
|  | `comment` | 주석 추가/수정 |

주의:

- 팀 컨벤션의 type 값을 우선한다.
- `refact`는 일반적인 `refactor`가 아니라 팀 문서 기준 type이다.
- 코드 삭제와 의존성 제거 모두 `remove`를 사용하므로 subject/body에서 대상을 명확히 쓴다.

## Subject Rules

제목 규칙:

1. 50자 이내로 작성한다.
2. 한글 기준 약 25자 이내를 권장한다.
3. 명령형 현재시제를 사용한다.
4. type 첫 글자는 소문자로 작성한다.
5. 마침표를 사용하지 않는다.

Good:

```text
♻️ refact: Spring AI 호환성 업데이트
```

Bad:

```text
♻️ refact: Spring AI 호환성 업데이트한다
♻️ refact: Spring AI 호환성 업데이트.
```

## Body Rules

본문 규칙:

- `-` 목록으로 내용을 구분한다.
- 왜 변경했는지(Why)를 중심으로 설명한다.
- 무엇을 변경했는지(What)를 구체적으로 나열한다.

예시:

```text
- Spring AI 1.0.0 GA 버전 대응 의존성 업데이트
- 불필요한 로그 제거 및 메시지 포맷 개선
```

## Jira Reference Rules

Jira ticket 규칙:

- `Ref. #` 접두어를 반드시 사용한다.
- Jira issue 번호를 정확히 기재한다.
- 본문과 한 줄 띄우고 작성한다.
- 여러 ticket은 comma로 구분한다.

Good:

```text
Ref. #S14P11A704-32, #S14P11A704-321
```

Bad:

```text
Ref. S14P11A704-32, S14P11A704-321
#S14P11A704-32, #S14P11A704-321
```

## PR Template

```markdown
## 제목 예시 (해당 템플릿에 맞게 제목 작성 후 MR 메세지에서는 지워주세요)
[be][feat]: Cloudflare 내규 조회 API 추가

## 어디로 merge 하나요?
{source_branch} -> {target_branch}

## ⏫ 어떤 JIRA 이슈와 연관되어 있나요?
* S14P11A704-

## ✨ 이 PR에서 핵심적으로 변경된 사항은 무엇일까요?
> 문제를 해결하면서 주요하게 변경된 사항들을 적어 주세요
*

## 핵심 변경 사항 외에 추가적으로 변경된 부분이 있나요?
> 없으면 "없음" 이라고 기재해 주세요
*

## Reviewer 분들이 이런 부분을 신경써서 봐 주시면 좋겠어요
> 개발 과정에서 다른 분들의 의견은 어떠한지 궁금했거나 크로스 체크가 필요하다고 느껴진 코드가 있다면 남겨주세요
*

## 이 PR에서 테스트 혹은 검증이 필요한 부분이 있을까요?
> 테스트가 필요한 항목이나 테스트 코드가 추가되었다면 함께 적어주세요
*

### PR 진행 시 이러한 점들을 참고해 주세요
* Reviewer 분들은 코드 리뷰 시 좋은 코드의 방향을 제시하되, 코드 수정을 강제하지 말아 주세요.
* Reviewer 분들은 좋은 코드를 발견한 경우, 칭찬과 격려를 아끼지 말아 주세요.
* Review는 특수한 케이스가 아니면 Reviewer로 지정된 시점 기준으로 1일 이내에 진행해 주세요.
* Comment 작성 시 Prefix로 P1, P2, P3 를 적어 주시면 Assignee가 보다 명확하게 Comment에 대해 대응할 수 있어요
    * P1 : 꼭 반영해 주세요 (Request Changes) - 이슈가 발생하거나 취약점이 발견되는 케이스 등
    * P2 : 반영을 적극적으로 고려해 주시면 좋을 것 같아요 (Comment)
    * P3 : 이런 방법도 있을 것 같아요 등의 사소한 의견입니다 (Chore)

---
## Assignee를 위한 CheckList
- [ ] 빌드 및 실행 테스트완료
- [ ] SQL 변경사항 검토 완료 (해당하는 경우)
```

## Pn Rule

| Prefix | 의미 | Review Type | 사용 기준 |
| --- | --- | --- | --- |
| `P1` | 꼭 반영해 주세요 | Request Changes | 이슈 발생 가능성, 취약점, NPE, 잘못된 상태 변경 등 merge 전 수정 필요 |
| `P2` | 반영을 적극적으로 고려해 주세요 | Comment | 가독성, 설계 개선, 대안 제시 등 적극 검토 필요 |
| `P3` | 사소한 의견입니다 | Comment / Chore | 취향, 네이밍 제안, 사소한 개선 아이디어 |

P1 예시:

```text
P1: 변수명이 명확하지 않아요. `teamName`은 어떤 팀인지 알 수 없습니다.
P1: NPE 발생 가능성이 있습니다. null 체크가 필요해요.
```

P2 예시:

```text
P2: 이 부분은 Optional로 처리해도 괜찮을 것 같아요.
P2: Stream API를 사용하면 가독성이 더 좋을 것 같습니다.
```

P3 예시:

```text
P3: 개인적으로는 builder 패턴이 더 보기 좋지만, 현재 방식도 괜찮습니다.
P3: 메서드명을 조금 더 구체적으로 하면 어떨까요?
```

## Review Type Guide

| Review Type | 설명 | 사용 시점 |
| --- | --- | --- |
| `Approve` | 코드에 큰 문제가 없으며 merge해도 괜찮은 경우 | P2, P3만 있거나 모든 이슈가 해결된 경우 |
| `Comment` | 참고 의견이나 논의가 필요한 사안이 있는 경우 | P2, P3 comment만 남긴 경우 |
| `Request Changes` | Merge 전에 반드시 수정되어야 할 이슈가 있는 경우 | P1 comment가 하나라도 있는 경우 |

## Resolve Rules

- 리뷰에서 제안한 수정이 반영된 경우 해당 comment는 Resolve 처리한다.
- 더 이상 논의가 필요 없는 경우에도 comment를 닫아 리뷰 흐름을 유지한다.
- P1 comment는 반드시 수정 후 Resolve 처리한다.

## Do Not

- Jira ticket 없이 `Ref. #` 형식을 임의로 채우지 않는다.
- PR description에 검증하지 않은 테스트 결과를 적지 않는다.
- P1 이슈가 남아 있는데 Approve로 처리하지 않는다.
- 팀 type 컨벤션을 일반 conventional commit type으로 임의 변경하지 않는다.
