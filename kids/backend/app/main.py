"""应用入口：挂载 API + H5 静态站点。

一条命令同时提供后端与 H5：
    uvicorn app.main:app --host 0.0.0.0 --port 8080
打开 http://localhost:8080 即为孩子端，http://localhost:8080/docs 是 API 文档。
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .config import H5_DIR, settings
from .db import init_db

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="3-12 岁英语启蒙 · AI 导师 + 习惯引擎 + 游戏化 + 家长报告",
    lifespan=lifespan,
)

# 允许 H5 / 移动客户端跨域联调；生产请收紧到自有域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health() -> dict:
    return {"ok": True, "app": "starsproud-kids", "llm": "online" if settings.llm_api_key else "offline"}


@app.get("/api/v1/health/echo")
def echo(request: Request) -> dict:
    """排障用：回显「服务端到底收到了哪些请求头」。

    预览代理/反代有时会过滤 Authorization，这个接口能一眼看出来，且不泄露具体值。
    """
    names = sorted(k.lower() for k in request.headers.keys())
    auth = request.headers.get("authorization") or ""
    custom = request.headers.get("x-starsprout-token") or ""
    return {
        "headers": names,
        "has_authorization": bool(auth),
        "authorization_scheme": auth.split(" ", 1)[0].lower() if auth else None,
        "has_custom_token": bool(custom),
        "has_query_token": bool(request.query_params.get("t")),
    }


app.include_router(router, prefix=settings.api_prefix)

if H5_DIR.exists():
    if (H5_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=H5_DIR / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(H5_DIR / "index.html")

    @app.get("/manifest.webmanifest")
    def manifest() -> FileResponse:
        return FileResponse(H5_DIR / "manifest.webmanifest")

    @app.get("/{path:path}")
    def spa(path: str) -> FileResponse:
        # 静态文件优先，其余交给前端路由
        candidate = (H5_DIR / path)
        if path and candidate.is_file() and H5_DIR in candidate.resolve().parents:
            return FileResponse(candidate)
        return FileResponse(H5_DIR / "index.html")
else:  # pragma: no cover
    @app.get("/")
    def no_ui() -> JSONResponse:
        return JSONResponse({"detail": "H5 未构建，请访问 /docs"})
