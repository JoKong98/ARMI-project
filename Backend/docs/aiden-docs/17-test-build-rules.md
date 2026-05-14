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

## Monitoring Validation

Backend monitoring 변경 후 권장 검증:

```bash
cd Backend
./gradlew compileJava
./gradlew test
```

Infra compose 검증:

```bash
cd Infra
docker compose --env-file .env.dev config --no-interpolate
```

주의:

- Infra compose config를 실행할 때는 secret interpolation을 막기 위해 반드시 `--no-interpolate`를 사용한다.
- `.env.dev` key 존재 여부는 확인할 수 있지만 실제 값은 출력하지 않는다.
- 로컬 workspace에 `.env.dev`가 없으면 compose 검증이 env file 부재로 막혔다고 보고하고, dashboard JSON 등 정적 파일 검증만 별도로 수행한다.
- 신규 monitoring test는 recorder/masker 실제 동작을 검증해야 한다.
- 기존 Agent 또는 Control PC flow assertion을 약화하지 않는다.
