"""두 저장소(mock/db)가 함께 쓰는 규칙 값. 앱 화면(app/lib/screens/part7.dart)과 맞춘다."""

import secrets
from datetime import timedelta

# 모임 인원: 앱의 '모임 초대' 화면이 최대 4명(나 + 친구 3명)이고, 화자도 A~D 4명까지
MAX_GROUP_MEMBERS = 4

# QR 초대 코드: 앱 화면의 남은 시간이 10분(600초)
INVITE_CODE_TTL = timedelta(minutes=10)
INVITE_CODE_LENGTH = 8
_CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 헷갈리는 0/O, 1/I 제외


def new_invite_code() -> str:
    return "".join(secrets.choice(_CODE_CHARS) for _ in range(INVITE_CODE_LENGTH))


def invite_join_url(group_id: str, code: str) -> str:
    """앱이 QR에 담고(qrInvitePayload) 스캔 때 확인하는(isEpisoInvite) 주소 형식."""
    return f"episo://join?group={group_id}&code={code}"


# 가입 약관 동의 항목: (키, 앱에 보이는 이름, 필수 여부). 앱의 약관동의 화면 순서와 같다.
AGREEMENT_ITEMS = [
    ("terms", "서비스이용약관", True),
    ("privacy", "개인정보 수집·이용", True),
    ("recording_ai", "대화 녹음 및 AI 분석", True),
    ("photo_ai", "프로필 사진 AI 참고", True),
    ("camera", "카메라", False),
    ("photo", "사진", False),
    ("notification", "알림", False),
]
# 앱 약관 화면에 이름 아래 작게 보이는 설명
AGREEMENT_DESCRIPTIONS = {
    "terms": "",
    "privacy": "",
    "recording_ai": "대화 기록 및 웹툰 생성에 사용",
    "photo_ai": "웹툰 캐릭터를 그릴 때 얼굴 참고 이미지로 사용 (그림 AI(OpenAI)로 전송)",
    "camera": "QR로 모임에 참여할 때 사용",
    "photo": "프로필 사진을 고를 때 사용",
    "notification": "모임 초대·친구 요청 알림",
}
AGREEMENT_KEYS = {k for k, _, _ in AGREEMENT_ITEMS}
REQUIRED_AGREEMENTS = {k for k, _, req in AGREEMENT_ITEMS if req}
# 녹음 동의는 가입 때 이 항목으로 받는다. 동의해 둔 참여자는 세션마다 다시 묻지 않는다.
RECORDING_CONSENT_ITEM = "recording_ai"
# 프로필 사진은 웹툰을 그릴 때 그림 AI(OpenAI)에 참고 이미지로 보내진다. 이 동의가 있어야 사진을 올릴 수 있다.
PHOTO_CONSENT_ITEM = "photo_ai"
MAX_TERMS_VERSION = 20
