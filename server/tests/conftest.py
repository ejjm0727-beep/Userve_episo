"""테스트 공통 설정.

내 PC의 .env 에 AI_MODE=remote 가 있어도 테스트는 실제 AI 서버를 부르지 않게 막는다
(환경 변수가 .env 보다 먼저 읽힌다).
"""

import os

os.environ["AI_MODE"] = "mock"
