from fastapi import APIRouter, Request

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check():
    return {"status": "ok"}


@router.post("/debug")
async def debug_log(data: dict, request: Request):
    print(f"=== [CLIENT DEBUG] {data} | Cookies: {request.cookies} ===", flush=True)
    return {"status": "ok"}
