"""FastAPI 应用入口。

一个进程同时提供 API 与前端静态文件托管，满足“单进程、单端口”的硬约束。
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .concurrency import QueueTimeoutError, inference_gate
from .config import settings
from .schemas import HealthResponse, TTSRequest, VoiceResponse
from .tts_engine import ModelAssetError, SynthesisError, engine
from .voices import list_voices

PACKAGE_DIR = Path(__file__).resolve().parent
APP_ROOT = PACKAGE_DIR.parent
PROJECT_ROOT = APP_ROOT.parent
STATIC_CANDIDATES = (
    # 本地源码布局：repo/frontend/dist
    PROJECT_ROOT / "frontend" / "dist",
    # Docker 运行时布局：/app/static
    APP_ROOT / "static",
    PROJECT_ROOT / "static",
)


def _static_dir() -> Path | None:
    """查找前端构建产物目录。

    本地开发优先使用 ``frontend/dist``；Docker 阶段会把构建产物复制到
    ``/app/static``。不存在时 API 仍可独立运行。
    """

    for candidate in STATIC_CANDIDATES:
        if (candidate / "index.html").exists():
            return candidate
    return None


@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用生命周期：启动时预加载模型，失败也保留健康检查可见性。"""

    try:
        await asyncio.to_thread(engine.load)
    except ModelAssetError:
        # 本地开发可能只想先调 API 骨架；缺模型时不让进程直接退出，
        # /health 会报告 model_loaded=false，/api/tts 会返回明确错误。
        pass
    yield


app = FastAPI(
    title="Kokoro 中文 TTS 服务",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    """把 FastAPI/Pydantic 默认 422 转为需求文档约定的 400。"""

    response = await request_validation_exception_handler(request, exc)
    response.status_code = 400
    return response


static_dir = _static_dir()
if static_dir is not None:
    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """健康检查，供容器编排探活。"""

    return HealthResponse(
        status="ok" if engine.is_loaded else "degraded",
        model_loaded=engine.is_loaded,
        default_voice=settings.default_voice,
        max_concurrency=settings.max_concurrency,
        queue_timeout=settings.queue_timeout,
    )


@app.get("/api/voices", response_model=list[VoiceResponse])
async def voices() -> list[dict[str, str]]:
    """返回可用中文音色列表。"""

    return list_voices()


@app.post(
    "/api/tts",
    responses={
        200: {"content": {"audio/wav": {}}},
        400: {"description": "请求参数非法"},
        503: {"description": "服务繁忙"},
    },
)
async def tts(request: TTSRequest) -> Response:
    """文本转语音，返回 WAV 音频字节流。"""

    try:
        async with inference_gate.slot():
            wav_bytes = await asyncio.to_thread(
                engine.synthesize_wav_bytes,
                request.text,
                voice=request.voice,
                speed=request.speed,
            )
    except QueueTimeoutError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (ValueError, SynthesisError, ModelAssetError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(content=wav_bytes, media_type="audio/wav")


@app.get("/", response_model=None)
async def index() -> FileResponse | dict[str, str]:
    """返回 Web GUI；前端未构建时返回 API 可用提示。"""

    if static_dir is None:
        return {"message": "前端尚未构建，请先运行 npm run build。API 可继续使用。"}
    return FileResponse(static_dir / "index.html")


@app.get("/{path:path}", response_model=None)
async def spa_fallback(path: str) -> FileResponse | dict[str, str]:
    """单页应用兜底路由，刷新页面时仍返回 index.html。"""

    if path.startswith("api/") or path == "health":
        raise HTTPException(status_code=404, detail="Not Found")
    if static_dir is None:
        return {"message": "前端尚未构建，请先运行 npm run build。"}
    return FileResponse(static_dir / "index.html")
