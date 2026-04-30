# PR Rules

Use this file as the source of truth for Infra merge request and PR policy in this repository.

## Status
- Current status: active
- Owner: team
- Last updated: 2026-04-29

## Title Format
```text
[be][feat]: Cloudflare 내규 조회 API 추가
```

- 제목은 영역과 type을 포함한 형식으로 작성합니다.
- MR 메시지 본문에는 제목 예시 안내 문구를 남기지 않습니다.

## Required Sections
Use the template below.

```markdown
## 제목 예시 (해당 템플릿에 맞게 제목 작성 후 MR 메세지에서는 지워주세요)
[be][feat]: Cloudflare 내규 조회 API 추가

## 어디로 merge 하나요?
{source_branch} -> {target_branch}

##  어떤 JIRA 이슈와 연관되어 있나요?
* S14P11A704-

##  이 PR에서 핵심적으로 변경된 사항은 무엇일까요?
> 문제를 해결하면서 주요하게 변경된 사항들을 적어 주세요
*

## 🔖 핵심 변경 사항 외에 추가적으로 변경된 부분이 있나요?
> 없으면 "없음" 이라고 기재해 주세요
*

## 🙏 Reviewer 분들이 이런 부분을 신경써서 봐 주시면 좋겠어요
> 개발 과정에서 다른 분들의 의견은 어떠한지 궁금했거나 크로스 체크가 필요하다고 느껴진 코드가 있다면 남겨주세요
*

## 🩺 이 PR에서 테스트 혹은 검증이 필요한 부분이 있을까요?
> 테스트가 필요한 항목이나 테스트 코드가 추가되었다면 함께 적어주세요
*

### 📌 PR 진행 시 이러한 점들을 참고해 주세요
* Reviewer 분들은 코드 리뷰 시 좋은 코드의 방향을 제시하되, 코드 수정을 강제하지 말아 주세요.
* Reviewer 분들은 좋은 코드를 발견한 경우, 칭찬과 격려를 아끼지 말아 주세요.
* Review는 특수한 케이스가 아니면 Reviewer로 지정된 시점 기준으로 1일 이내에 진행해 주세요.
* Comment 작성 시 Prefix로 P1, P2, P3 를 적어 주시면 Assignee가 보다 명확하게 Comment에 대해 대응할 수 있어요
    * P1 : 꼭 반영해 주세요 (Request Changes) - 이슈가 발생하거나 취약점이 발견되는 케이스 등
    * P2 : 반영을 적극적으로 고려해 주시면 좋을 것 같아요 (Comment)
    * P3 : 이런 방법도 있을 것 같아요~ 등의 사소한 의견입니다 (Chore)

---
## 📝 Assignee를 위한 CheckList
- [ ] 빌드 및 실행 테스트완료
- [ ] SQL 변경사항 검토 완료 (해당하는 경우)
```

## Verification Rules
- PR 본문에 테스트 또는 검증 필요 항목을 반드시 적습니다.
- Assignee checklist에서 빌드 및 실행 테스트 완료 여부를 표시합니다.
- SQL 변경사항이 있으면 별도 검토 여부를 표시합니다.
- Infra 및 배포 작업은 `구성 추가`와 `실서버 검증 완료`를 구분해서 적습니다.

## Reviewer Rules
- Reviewer는 좋은 코드의 방향을 제시하되 코드 수정을 강제하지 않습니다.
- 좋은 코드를 발견한 경우 칭찬과 격려를 남깁니다.
- 특수한 케이스가 아니면 Reviewer 지정 시점 기준 1일 이내에 review를 진행합니다.

## Merge Policy
- `Request Changes`가 필요한 이슈가 남아 있으면 merge하지 않습니다.

## Infra / Deployment Notes
- For Infra and deployment work, distinguish between:
  - configuration added
  - deployment verified
- Do not describe runtime deployment as complete unless the target environment was actually tested.

## Pn Rule

| Prefix | 의미 | Review Type | 예시 |
| --- | --- | --- | --- |
| `P1` | 꼭 반영해 주세요 | Request Changes | `P1: NPE 발생 가능성이 있습니다. null 체크가 필요해요.` |
| `P2` | 반영을 적극적으로 고려해 주시면 좋을 것 같아요 | Comment | `P2: Stream API를 사용하면 가독성이 더 좋을 것 같습니다.` |
| `P3` | 이런 방법도 있을 것 같아요~ 등의 사소한 의견입니다 | Comment (Chore) | `P3: 메서드명을 조금 더 구체적으로 하면 어떨까요?` |

## Review Type Guide

| Review Type | 설명 | 사용 시점 |
| --- | --- | --- |
| `Approve` | 코드에 큰 문제가 없으며 merge해도 괜찮은 경우 | `P2`, `P3`만 있거나 모든 이슈가 해결된 경우 |
| `Comment` | 참고 의견이나 논의가 필요한 사안이 있는 경우 | `P2`, `P3` 코멘트만 남긴 경우 |
| `Request Changes` | merge 전에 반드시 수정되어야 할 이슈가 있는 경우 | `P1` 코멘트가 하나라도 있는 경우 |

## Comment Resolve Rules
- 리뷰에서 제안한 수정이 반영된 경우 해당 comment는 `Resolve` 처리합니다.
- 더 이상 논의가 필요 없는 경우에도 comment를 닫아 리뷰 흐름을 유지합니다.
- `P1` 코멘트는 반드시 수정 후 `Resolve` 처리합니다.

## Reference
- Thanks to 윤섭
- `코드 리뷰 문화를 리뷰해 봐요 (코드 리뷰 프로세스 개선 & PR Reminder Bot 개발 이야기)`
