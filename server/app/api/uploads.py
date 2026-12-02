"""업로드 파일 읽기. 상한보다 크면 끝까지 읽지 않고 413 으로 끊는다."""

from fastapi import UploadFile

from app.core import errors

CHUNK = 1024 * 1024


async def read_limited(file: UploadFile, limit: int, message: str) -> bytes:
    buf = bytearray()
    while chunk := await file.read(CHUNK):
        buf += chunk
        if len(buf) > limit:
            raise errors.too_large(message)
    return bytes(buf)
