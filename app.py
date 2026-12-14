"""Loopback-only chat server. Serve the chat page and no other project files."""
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from rag import answer


async def home(request):
    return FileResponse(Path(__file__).with_name("chat.html"), headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; "
                                  "script-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'",
    })


async def ask(request):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        return JSONResponse({}, status_code=415)
    try:
        data = await request.json()
    except ValueError:
        return JSONResponse({}, status_code=400)
    question = data.get("question") if isinstance(data, dict) else None
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600:
        return JSONResponse({}, status_code=400)
    try:
        result = await run_in_threadpool(answer, question.strip())
    except Exception:
        return JSONResponse({"error": "Handbook unavailable"}, status_code=503)
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


app = Starlette(
    routes=[Route("/", home), Route("/ask", ask, methods=["POST"])],
    middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])],
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8501, access_log=False)
