"""应用入口：挂载 API + H5 静态站点。

一条命令同时提供后端与 H5：
    uvicorn app.main:app --host 0.0.0.0 --port 8080
打开 http://localhost:8080 即为孩子端，http://localhost:8080/docs 是 API 文档。
"""
from __future__ import annotations

from contextlib import asynccontextmanager

import time
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .admin_api import router as admin_router
from .api import router
from .config import ADMIN_DIR, H5_DIR, settings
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


# ------------------------------------------------------------------ 轻量可观测性
# 进程内计数器：演示环境不需要 Prometheus，但要能回答「有没有 5xx、哪里慢、限流打了多少」。
_METRICS: dict = {
    "started_at": datetime.now(timezone.utc).isoformat(),
    "requests": 0,
    "errors_5xx": 0,
    "rate_limited": 0,
    "total_ms": 0.0,
    "by_status": {},
    "by_path": {},
}
for _bucket in ("by_status", "by_path"):
    _METRICS[_bucket] = {}


@app.middleware("http")
async def _count_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - started) * 1000
    path = request.url.path
    # 静态资源不进统计，只看 API
    if path.startswith("/api/"):
        key = path
        if key.startswith("/api/v1/lesson/"):
            key = "/api/v1/lesson/{sid}/" + path.rsplit("/", 1)[-1]
        _METRICS["requests"] += 1
        _METRICS["total_ms"] += elapsed
        if response.status_code >= 500:
            _METRICS["errors_5xx"] += 1
        if response.status_code == 429:
            _METRICS["rate_limited"] += 1
        _METRICS["by_status"][response.status_code] = _METRICS["by_status"].get(response.status_code, 0) + 1
        bucket = _METRICS["by_path"].setdefault(key, {"count": 0, "ms": 0.0, "slowest_ms": 0.0})
        bucket["count"] += 1
        bucket["ms"] += elapsed
        bucket["slowest_ms"] = max(bucket["slowest_ms"], elapsed)
    return response


@app.get("/api/v1/health")
def health() -> dict:
    return {"ok": True, "app": "starsproud-kids", "llm": "online" if settings.llm_api_key else "offline"}


@app.get("/api/v1/metrics")
def metrics() -> dict:
    requests = max(1, _METRICS["requests"])
    slow = sorted(
        (
            {"path": k, "count": v["count"], "avg_ms": round(v["ms"] / v["count"], 1), "max_ms": round(v["slowest_ms"], 1)}
            for k, v in _METRICS["by_path"].items()
        ),
        key=lambda x: -x["max_ms"],
    )[:8]
    return {
        "uptime_since": _METRICS["started_at"],
        "requests": _METRICS["requests"],
        "avg_ms": round(_METRICS["total_ms"] / requests, 1),
        "errors_5xx": _METRICS["errors_5xx"],
        "rate_limited": _METRICS["rate_limited"],
        "by_status": _METRICS["by_status"],
        "slowest": slow,
    }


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
app.include_router(admin_router, prefix=settings.api_prefix + "/admin", tags=["admin"])

# 运营后台：/admin 是独立静态页，不走孩子端 SPA（路由必须先于 catch-all 注册）
if ADMIN_DIR.exists():
    app.mount("/admin/static", StaticFiles(directory=ADMIN_DIR), name="admin-static")

    @app.get("/admin", include_in_schema=False)
    def admin_page() -> FileResponse:
        return FileResponse(ADMIN_DIR / "index.html")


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
