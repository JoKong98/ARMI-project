from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))

CONVERSATION = [
    ("USER", "안녕하세요, 오늘 날씨가 참 좋네요."),
    ("AI", "네, 오늘 날씨 정말 맑죠. 기분은 좀 어떠세요?"),
    ("USER", "몸이 좀 무겁긴 한데 그래도 괜찮아요."),
    ("AI", "많이 힘드시진 않죠? 필요한 거 있으면 말씀해 주세요."),
    ("USER", "물 한 잔 마시고 싶어요."),
    ("AI", "바로 가져다드릴게요."),
    ("USER", "저는 원래 물보다 주스를 더 좋아하는데."),
    ("AI", "어떤 주스 좋아하세요?"),
    ("USER", "오렌지 주스요. 예전부터 오렌지 주스를 즐겨 마셨어요."),
    ("AI", "기억해 둘게요. 다음엔 오렌지 주스 드릴게요."),
    ("USER", "감사해요. 우리 딸이 맨날 사다줬는데."),
    ("AI", "따님이 자주 오세요?"),
    ("USER", "서울에 사는데 주말마다 와요. 딸이 셋인데 막내가 제일 자주 오죠."),
    ("AI", "가족이 많으시네요. 좋으시겠어요."),
    ("USER", "그럼요. 손자도 둘이나 있어요. 큰 딸 아들이에요."),
    ("AI", "손자분들은 몇 살이에요?"),
    ("USER", "하나는 여섯 살, 하나는 세 살이에요. 볼 때마다 너무 귀엽죠."),
    ("AI", "그러시겠어요. 얼른 나으셔서 손자들 많이 보세요."),
    ("USER", "맞아요. 빨리 나아야지. 근데 밤에 잠이 잘 안 와요."),
    ("AI", "잠이 안 오세요? 언제부터요?"),
    ("USER", "입원하고 나서부터요. 병원이 너무 밝고 시끄러워서."),
    ("AI", "환경이 바뀌어서 그럴 수 있어요. 안대나 귀마개 드릴까요?"),
    ("USER", "귀마개는 좀 답답할 것 같고, 안대 주시면 좋겠어요."),
    ("AI", "알겠어요, 안대 가져다드릴게요."),
    ("USER", "고마워요. 저 원래 집에선 11시에 자고 6시에 일어났는데."),
    ("AI", "규칙적으로 생활하셨네요."),
    ("USER", "네, 평생 그렇게 살았어요. 부산에서 어부 했거든요."),
    ("AI", "부산 출신이세요? 바다 가까이 사셨겠네요."),
    ("USER", "40년 동안 배 탔죠. 이제 은퇴했지만."),
    ("AI", "40년이요, 대단하세요."),
    ("USER", "그때가 좋았어요. 새벽에 나가서 고기 잡고, 온 가족이 부두에서 기다리고."),
    ("AI", "낭만적이네요. 가족들이 많이 기다렸겠어요."),
    ("USER", "아내가 항상 나왔어요. 지금은 하늘나라에 있지만."),
    ("AI", "그러셨군요. 많이 보고 싶으시겠어요."),
    ("USER", "그렇죠. 근데 딸들이 잘 챙겨줘서 괜찮아요."),
    ("AI", "든든한 가족이 있으셔서 다행이에요."),
    ("USER", "배고프네요. 밥은 언제 나와요?"),
    ("AI", "점심이 12시에 나와요. 지금 11시 반이니까 조금만 기다리세요."),
    ("USER", "오늘 메뉴가 뭐예요?"),
    ("AI", "오늘은 죽이랑 나물 반찬이에요."),
    ("USER", "죽은 별로 안 좋아하는데. 너무 싱거워서."),
    ("AI", "입맛에 안 맞으실 수 있어요. 기록해 둘게요."),
    ("USER", "예전엔 매운 걸 잘 먹었는데 요즘은 속이 좀 안 좋아서."),
    ("AI", "그러시군요. 자극적인 음식은 당분간 피하시는 게 좋을 것 같아요."),
    ("USER", "알아요. 근데 김치찌개가 너무 먹고 싶어요."),
    ("AI", "호전되시면 드실 수 있을 거예요."),
    ("USER", "그렇겠죠. 운동은 좀 해도 돼요?"),
    ("AI", "가벼운 복도 걷기 정도는 괜찮아요. 무리하진 마세요."),
    ("USER", "알겠어요. 저 원래 매일 아침 30분씩 걸었거든요."),
    ("AI", "건강 관리를 잘 하셨네요."),
    ("USER", "바다 근처에 살다 보니까 산책로가 잘 돼 있어서요."),
    ("AI", "부산 바닷가 산책로 좋죠."),
    ("USER", "맞아요. 거기서 가족들이랑 산책하던 게 참 좋았어요."),
    ("AI", "좋은 추억이네요."),
    ("USER", "텔레비전 좀 틀어줄 수 있어요?"),
    ("AI", "네, 어떤 채널로 틀어드릴까요?"),
    ("USER", "뉴스요. 저 뉴스 매일 챙겨봐요."),
    ("AI", "알겠어요, 뉴스 틀어드릴게요."),
    ("USER", "고마워요. 아 근데 오른손이 좀 불편해서 리모컨 들기가 힘드네요."),
    ("AI", "오른손이 불편하시군요. 리모컨 왼쪽에 놔드릴게요."),
    ("USER", "그렇게 해주시면 좋겠어요. 감사해요."),
    ("AI", "더 필요한 거 있으시면 말씀해 주세요."),
    ("USER", "등이 좀 아파요. 오래 누워 있어서 그런지."),
    ("AI", "자세 바꿔드릴까요? 쿠션 받쳐드릴게요."),
    ("USER", "네, 그렇게 해주세요."),
    ("AI", "이제 좀 편하세요?"),
    ("USER", "훨씬 낫네요. 고마워요."),
    ("AI", "다행이에요."),
    ("USER", "아까 주스 얘기했는데, 사실 요즘은 오렌지 주스보다 사과 주스가 더 좋아요."),
    ("AI", "아, 사과 주스로 바뀌셨군요. 기억해 둘게요."),
    ("USER", "나이 들면 입맛이 바뀌더라고요."),
    ("AI", "그렇죠. 말씀해 주셔서 감사해요."),
    ("USER", "딸한테 연락 좀 해줄 수 있어요? 막내 딸 번호가 010-1234-5678인데."),
    ("AI", "연락처는 제가 직접 연락하는 건 어렵고, 간호사 선생님께 말씀드릴게요."),
    ("USER", "아 그렇구나. 알겠어요."),
    ("AI", "다른 필요한 거 있으세요?"),
    ("USER", "피곤하네요. 낮잠 좀 자야겠어요."),
    ("AI", "쉬세요. 필요하면 불러주세요."),
    ("USER", "저 낮잠을 보통 한 시간 자거든요. 그 시간엔 방해 안 해줬으면 해요."),
    ("AI", "알겠어요. 오후 1시에서 2시 사이엔 방해 안 할게요."),
    ("USER", "고마워요."),
    ("AI", "편히 쉬세요."),
    ("USER", "일어났어요. 개운하네요."),
    ("AI", "잘 주무셨어요? 물 드실래요?"),
    ("USER", "네, 주세요."),
    ("AI", "가져다드릴게요."),
    ("USER", "손자 사진 보여드려도 돼요?"),
    ("AI", "물론이죠! 보여주세요."),
    ("USER", "여섯 살짜리가 요즘 태권도를 배우는데 실력이 늘었더라고요."),
    ("AI", "대견하네요!"),
    ("USER", "맞아요. 세 살짜리는 아직 아기 같은데 너무 귀엽죠."),
    ("AI", "빨리 나으셔서 손자들 보러 가셔야겠어요."),
    ("USER", "그게 제일 큰 목표예요. 퇴원하면 막내 딸 집에 가서 손자들 볼 거예요."),
    ("AI", "금방 좋아지실 거예요."),
    ("USER", "저 요즘 책 읽는 게 취미인데 여기 책 있나요?"),
    ("AI", "병원 1층에 작은 도서관이 있어요. 보호자 분이 빌려오실 수 있어요."),
    ("USER", "아 그래요? 다음에 딸이 오면 빌려오라고 해야겠네요."),
    ("AI", "좋은 생각이에요. 어떤 장르 좋아하세요?"),
    ("USER", "역사 소설이요. 특히 조선시대 이야기를 좋아해요."),
    ("AI", "취향이 확실하시네요."),
    ("USER", "젊었을 때부터 역사에 관심이 많았어요."),
    ("AI", "좋은 취미예요."),
    ("USER", "저녁은 뭐 나와요?"),
    ("AI", "오늘 저녁은 미음이에요."),
    ("USER", "미음도 좀 싫은데. 뭔가 씹을 수 있는 게 먹고 싶어요."),
    ("AI", "담당 선생님께 여쭤볼게요."),
    ("USER", "부탁해요. 저 식욕이 없어서 좀 먹고 싶은 게 나와야 먹을 것 같아요."),
    ("AI", "말씀 전달드릴게요."),
    ("USER", "고마워요. 오늘 하루 도와줘서 감사해요."),
    ("AI", "별말씀을요. 필요하면 언제든 말씀해 주세요."),
]


def build_messages(start: datetime) -> list[dict]:
    messages = []
    for i, (speaker, text) in enumerate(CONVERSATION):
        messages.append({
            "chatMessageId": 9000 + i,
            "requestId": 7000 + i,
            "speaker": speaker,
            "text": text,
            "intent": None,
            "taskType": None,
            "createdAt": (start + timedelta(seconds=i * 30)).isoformat(),
        })
    return messages


def main() -> None:
    base_url = os.getenv("MEMORY_WORKER_BASE_URL", "http://localhost:8001").rstrip("/")
    token = (
        os.getenv("SPRING_TO_AGENT_TOKEN")
        or os.getenv("AGENT_OUTBOUND_TOKEN")
        or "local-outbound-token"
    )
    header_name = os.getenv("INTERNAL_API_TOKEN_HEADER", "X-Internal-Token")

    start = datetime(2026, 5, 14, 9, 0, 0, tzinfo=KST)
    messages = build_messages(start)

    print(f"메시지 수: {len(messages)}개")

    payload = {
        "sessionId": 5001,
        "patientId": 201,
        "tabletId": "TAB-01",
        "bedStationId": 5,
        "startedAt": start.isoformat(),
        "endedAt": (start + timedelta(hours=2)).isoformat(),
        "messages": messages,
    }

    request = urllib.request.Request(
        f"{base_url}/internal/api/v1/agent/memory/session",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            header_name: token,
        },
        method="POST",
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.loads(response.read().decode("utf-8"))
            elapsed = time.time() - t0
            print(json.dumps(body, ensure_ascii=False, indent=2))
            print(f"응답 시간: {elapsed:.2f}s")
            print("백그라운드에서 LLM 처리 중... 로그 확인: tail -f /tmp/memory_worker.log")
            raise SystemExit(0 if response.status == 202 and body.get("success") is True else 1)
    except urllib.error.HTTPError as error:
        print(error.read().decode("utf-8"))
        raise


if __name__ == "__main__":
    main()
