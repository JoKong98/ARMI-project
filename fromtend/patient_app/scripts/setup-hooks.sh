#!/bin/bash

# 1. 경로 설정
PROJECT_HOOK="scripts/hooks/add-jira-ticket.sh"
GIT_HOOK_FILE=".git/hooks/prepare-commit-msg"

# 2. scripts/hooks 폴더가 없다면 생성 (보안용)
mkdir -p scripts/hooks

# 3. 로직 파일에 실행 권한 부여
chmod +x "$PROJECT_HOOK"

# 4. .git/hooks/prepare-commit-msg 파일 생성 또는 업데이트
# 기존 파일이 있으면 내용을 유지하면서 상단에 호출 코드 삽입
if [ -f "$GIT_HOOK_FILE" ]; then
    # 이미 등록되어 있는지 확인
    if grep -q "$PROJECT_HOOK" "$GIT_HOOK_FILE"; then
        echo "ℹ️ 이미 팀 훅이 설정되어 있습니다."
    else
        # 기존 내용 앞에 호출 코드 삽입
        sed -i "1a \\n# 팀 공통 로직 호출\\n./$PROJECT_HOOK \"\$@\"" "$GIT_HOOK_FILE"
        echo "✅ 기존 훅에 팀 로직을 추가했습니다."
    fi
else
    # 파일이 없으면 새로 생성
    cat <<EOF > "$GIT_HOOK_FILE"
#!/bin/bash

# 팀 공통 로직 실행 (지라 티켓 자동화)
./$PROJECT_HOOK "\$@"
EOF
    echo "✅ 팀 공통 Git Hook 설정을 완료했습니다."
fi

# 5. 최종 훅 파일에 실행 권한 부여
chmod +x "$GIT_HOOK_FILE"