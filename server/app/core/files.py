"""녹음·사진 파일 저장소.

1안: 서버 PC의 폴더(`STORAGE_DIR`, 기본 server/data/files — .gitignore 됨)에 저장한다.
클라우드 저장소(S3 등)로 바꿀 때는 같은 메서드(put/get/delete)를 가진 클래스를 만들어 끼우면 된다.

- 파일 이름(key)은 서버가 정한다 (사용자가 보낸 파일 이름은 쓰지 않는다).
- 저장은 임시 파일에 쓴 뒤 바꿔치기해서, 쓰다 만 파일이 남지 않게 한다.
- 삭제는 없는 파일이어도 오류 없이 넘어간다 (여러 경로에서 지워도 안전).
"""

from __future__ import annotations

import os
import re
import tempfile
import uuid
from pathlib import Path

_KEY = re.compile(r"^(recordings|photos|episodes)/[A-Za-z0-9._-]{1,120}$")

# 받는 형식과 저장할 확장자. 여기에 없는 형식은 받지 않는다.
AUDIO_TYPES = {
    "audio/mp4": ".m4a", "audio/m4a": ".m4a", "audio/x-m4a": ".m4a", "audio/aac": ".aac",
    "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav",
    "audio/wave": ".wav", "audio/webm": ".webm", "audio/ogg": ".ogg", "audio/flac": ".flac",
}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
_TYPE_BY_EXT = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

# 크기 상한: 녹음은 Cloudflare 무료 요금제 요청 상한(100MB)보다 여유 있게 90MB (1시간 m4a ≈ 58MB), 사진은 10MB
MAX_RECORDING_BYTES = 90 * 1024 * 1024
MAX_PHOTO_BYTES = 10 * 1024 * 1024


def base_type(content_type: str | None) -> str:
    """'audio/mp4; codecs=...' → 'audio/mp4'"""
    return (content_type or "").split(";", 1)[0].strip().lower()


def recording_key(session_id: str, content_type: str) -> str:
    return f"recordings/{session_id}{AUDIO_TYPES[base_type(content_type)]}"


def photo_key(user_id: str, content_type: str) -> str:
    # 올릴 때마다 새 이름 → 앱이 예전 사진을 캐시에서 보여 주지 않게
    return f"photos/{user_id}-{uuid.uuid4().hex[:8]}{IMAGE_TYPES[base_type(content_type)]}"


def image_type_for(key: str) -> str:
    return _TYPE_BY_EXT.get(Path(key).suffix, "application/octet-stream")


def check_key(key: str) -> str:
    if not _KEY.fullmatch(key or "") or ".." in key:
        raise ValueError(f"잘못된 파일 key: {key!r}")
    return key


class LocalFileStorage:
    """서버 PC 폴더에 저장."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".upload-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def delete(self, key: str | None) -> None:
        if key:
            self._path(key).unlink(missing_ok=True)


class MemoryFileStorage:
    """테스트·메모리 모드용. 서버를 끄면 사라진다."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def put(self, key: str, data: bytes) -> None:
        self.files[check_key(key)] = bytes(data)

    def get(self, key: str) -> bytes | None:
        return self.files.get(check_key(key))

    def delete(self, key: str | None) -> None:
        if key:
            self.files.pop(check_key(key), None)
