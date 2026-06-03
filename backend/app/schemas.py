"""API 请求与响应模型。

所有面向 HTTP 的参数校验集中在这里，路由函数只负责串联业务流程。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .config import settings


class TTSRequest(BaseModel):
    """``POST /api/tts`` 请求体。"""

    text: str = Field(..., description="要合成的文本，支持中英混排")
    voice: str | None = Field(default=None, description="音色 id，缺省使用默认中文音色")
    speed: float = Field(default=1.0, ge=0.5, le=2.0, description="语速，范围 0.5-2.0")
    format: Literal["wav"] = Field(default="wav", description="当前阶段仅支持 WAV")

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        """校验文本非空且不超过最大长度。"""

        stripped = value.strip()
        if not stripped:
            raise ValueError("文本不能为空")
        if len(stripped) > settings.max_text_len:
            raise ValueError(f"文本长度不能超过 {settings.max_text_len} 个字符")
        return stripped


class VoiceResponse(BaseModel):
    """音色展示项。"""

    id: str
    gender: str
    display_name: str


class HealthResponse(BaseModel):
    """健康检查响应。"""

    status: str
    model_loaded: bool
    default_voice: str
    max_concurrency: int
    queue_timeout: float


class ErrorResponse(BaseModel):
    """统一错误响应，方便前端展示。"""

    detail: str
