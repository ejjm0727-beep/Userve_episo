from fastapi import FastAPI

app = FastAPI(title="episo API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """서버가 살아 있는지 확인하는 엔드포인트."""
    return {"status": "ok"}
