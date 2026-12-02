"""API 오류 형식. 모든 오류는 {"error": {"code", "message"}} 로 돌려준다 (docs/api.md §0)."""


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message}}


def bad_request(message: str) -> ApiError:
    return ApiError(400, "VALIDATION_ERROR", message)


def unauthorized(message: str = "로그인이 필요해요.") -> ApiError:
    return ApiError(401, "UNAUTHORIZED", message)


def forbidden(message: str = "접근 권한이 없어요.") -> ApiError:
    return ApiError(403, "FORBIDDEN", message)


def not_found(message: str = "찾을 수 없어요.") -> ApiError:
    return ApiError(404, "NOT_FOUND", message)


def conflict(message: str, code: str = "INVALID_STATE") -> ApiError:
    return ApiError(409, code, message)


def photo_consent_required() -> ApiError:
    return ApiError(409, "PHOTO_AI_CONSENT_REQUIRED",
                    "프로필 사진을 웹툰 AI 참고 이미지로 쓰는 데 동의해야 사진을 올릴 수 있어요. (약관 동의)")


def consent_incomplete() -> ApiError:
    return ApiError(409, "CONSENT_INCOMPLETE", "참여자 전원이 동의해야 녹음을 시작할 수 있어요.")


def too_large(message: str) -> ApiError:
    return ApiError(413, "FILE_TOO_LARGE", message)
