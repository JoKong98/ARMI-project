#!/bin/bash

# 1. 현재 브랜치 이름 가져오기
NAME=$(git branch | grep '*' | sed 's/* //')

# 2. 브랜치 이름에서 지라 티켓 번호 패턴 추출 (예: S14P11A704-12)
# 프로젝트 코드에 맞게 정규식을 조정할 수 있습니다.
ISSUE_NUMBER=$(echo $NAME | grep -oE "[A-Z0-9]+-[0-9]+")

# 3. 티켓 번호가 존재하고, 커밋 메시지에 아직 해당 번호가 없는 경우에만 추가
if [ -n "$ISSUE_NUMBER" ]; then
    # 커밋 메시지 파일($1)에 해당 번호가 있는지 확인
    if ! grep -q "$ISSUE_NUMBER" "$1"; then
        echo -e "\nRef. #$ISSUE_NUMBER" >> "$1"
        echo "✅ 커밋 메시지에 지라 티켓 번호($ISSUE_NUMBER)가 추가되었습니다."
    fi
fi