# Test / Build Rules

## 기본 원칙
- 변경 범위와 관련된 테스트만 우선 실행한다.
- 전체 테스트는 사용자가 요청하거나 PR 전 검증 단계에서만 실행한다.
- 실패 로그는 전체 출력하지 않고 실패한 테스트명, 원인, 관련 stack trace만 확인한다.

## 권장 명령 순서

1. 변경 파일 확인
   - git diff --name-only
   - git diff --stat

2. 컴파일 확인
   - ./gradlew compileJava

3. 관련 테스트 실행
   - ./gradlew test --tests "*관련테스트명*"

4. 전체 검증이 필요할 때만 실행
   - ./gradlew test
   - ./gradlew build

## 금지
- 관련 없는 전체 테스트를 반복 실행하지 않는다.
- Gradle 로그 전체를 그대로 읽지 않는다.
- 실패 원인과 무관한 긴 stack trace를 계속 출력하지 않는다.