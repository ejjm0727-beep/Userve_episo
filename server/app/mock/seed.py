"""목업 예시 데이터. 프론트 `app/lib/data.dart`와 같은 내용을 서버 형식으로 옮긴 것.

실제 사람 정보가 아닌 가상의 데모 데이터다. DB가 붙으면 이 파일은 개발용 초기 데이터로만 쓴다.
"""

import uuid

_NS = uuid.UUID("6f1c2a8e-0e8b-4c55-9a35-3c6b1f0e0a11")


def demo_id(key: str) -> str:
    """같은 키에서 항상 같은 UUID를 만든다 (재시작해도 ID가 바뀌지 않게)."""
    return str(uuid.uuid5(_NS, key))


# 데모 친구들 (키, 이름, 핸들)
DEMO_USERS = [
    ("soyeon", "박소연", "@soyeon.zip"),
    ("minji", "김민지", "@minz.log"),
    ("jihoon", "이지훈", "@hooniverse"),
    ("seojun", "오서준", "@jun.oh"),
    ("yuna", "최유나", "@yunarchive"),
]

# 새 사용자와 처음부터 친구인 사람 / 친구 요청을 보낸 사람
DEMO_FRIENDS = ["soyeon", "minji", "jihoon"]
DEMO_INCOMING_REQUEST = "seojun"

# 모임: 키, 이름, 표지 문구, 표지 번호, 멤버(나 제외)
DEMO_GROUPS = [
    ("mangwon", "망원동 삼총사", ["비만 오면", "더 신나는 사람들"], 0, ["soyeon", "minji"]),
    ("hangang", "한강 산책부", ["천천히 걸으며", "쌓아 온 이야기"], 1, ["soyeon", "minji", "jihoon"]),
    ("lunch", "점심 원정대", ["오늘의 메뉴도", "우리답게 정복 완료"], 2, ["jihoon", "minji", "seojun"]),
]

# 저장된 회차: 모임 키 → [(번호, 제목, 날짜)]
DEMO_EPISODES = {
    "mangwon": [
        (1, "우리의 첫 캠핑 대참사", "2026-04-12"),
        (2, "새벽 두 시의 떡볶이", "2026-05-28"),
        (3, "우산 하나, 마음은 셋", "2026-06-14"),
    ],
    "hangang": [
        (1, "벚꽃길에서 생긴 일", "2026-03-30"),
        (2, "노을 아래 천천히", "2026-06-08"),
    ],
    "lunch": [
        (1, "첫 점심 원정", "2026-04-03"),
        (2, "예약 없는 맛집 도전기", "2026-04-25"),
        (3, "김치찌개냐 파스타냐", "2026-05-14"),
        (4, "비빔밥 대통합 작전", "2026-05-31"),
        (5, "마지막 한입의 주인", "2026-06-12"),
    ],
}

# 그림체 정의 (데이터로 관리)
COMIC_STYLES = [
    {"key": "retro-anime", "name": "레트로 애니툰", "description": "따뜻한 필름 색감과 클래식한 선", "image": "styles/retro-anime.png"},
    {"key": "kitsch-doodle", "name": "키치 낙서툰", "description": "크레용 질감과 발랄한 낙서", "image": "styles/kitsch-doodle.png"},
    {"key": "3d-anime", "name": "3D 애니툰", "description": "입체적인 캐릭터와 포근한 조명", "image": "styles/3d-anime.png"},
]

# 분석 결과 목업: 화자별 예시 대사 (A~D)
SPEAKER_SAMPLES = ["비 온다, 우산 있는 사람?", "내 우산에 다 들어와!", "진짜 가능한 거 맞아?", "마음만은 가능했지!"]

# 장면 후보 목업 (시간은 밀리초). 추천 근거는 모델의 '추정'이다.
SCENE_CANDIDATES = [
    {
        "start_ms": 198_000, "end_ms": 242_000,
        "title": "비 오는 날의 우산 작전",
        "quote": "“분명 셋이 들어갈 수 있다며?”\n“마음만은 가능했지.”",
        "rationale": "서로 젖으면서도 웃음을 멈추지 못한 순간이라 추천했어요.",
    },
    {
        "start_ms": 401_000, "end_ms": 440_000,
        "title": "소연이의 완벽한 길 찾기",
        "quote": "“여기가 지름길이야.”\n“근데 왜 아까 그 편의점이 또 보여?”",
        "rationale": "자신만만한 말과 반전이 자연스럽게 이어져 재미있는 장면이에요.",
    },
    {
        "start_ms": 485_000, "end_ms": 532_000,
        "title": "십 년 뒤에도 오늘처럼",
        "quote": "“그때도 이렇게 모일까?”\n“그럼, 우산은 더 큰 걸로 사자.”",
        "rationale": "오늘의 농담이 오래 함께하자는 약속으로 이어진 따뜻한 순간이에요.",
    },
]

# 4컷 목업: (장면 설명, 화자 라벨, 대사). 화자 라벨은 목소리 연결 결과로 사람에 매핑된다.
PANELS = [
    ("rain", "A", "비 온다! 우산 있는 사람?"),
    ("umbrella", "B", "내 우산에 셋 다 들어와!"),
    ("splash", "C", "분명 셋이 가능하다며?"),
    ("laugh", "B", "마음만은 가능했지!"),
]

MOCK_MODEL_VERSION = "mock-0"
