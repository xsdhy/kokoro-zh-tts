"""运行时配置。

阶段 1 主要实现函数级 TTS 引擎，但配置项先集中在这里，后续 API、Docker
阶段可以直接复用，避免把模型路径和默认参数散落到多个模块里。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _cpu_count() -> int:
    """获取 CPU 核数；拿不到时回退 1，保证容器极简环境也能启动。"""

    return os.cpu_count() or 1


def _int_env(name: str, default: int) -> int:
    """读取正整数环境变量；非法值回退默认值，保证零配置也能启动。"""

    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _float_env(name: str, default: float) -> float:
    """读取浮点环境变量；主要给后续可选调参预留。"""

    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _default_model_dir() -> Path:
    """推导默认模型目录。

    本地开发时项目根目录下的 ``models/`` 最方便；Docker 运行时也会把资产放到
    ``/app/models``，两者都可通过 ``MODEL_DIR`` 覆盖。
    """

    current_file = Path(__file__).resolve()
    candidates = (
        # 本地源码布局：repo/backend/app/config.py -> repo/models
        current_file.parents[2] / "models",
        # Docker 运行时布局：/app/app/config.py -> /app/models
        current_file.parents[1] / "models",
        Path("/app/models"),
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


@dataclass(frozen=True)
class Settings:
    """服务配置。

    所有字段都带默认值，满足需求文档里“配置可选不可必”的约束。
    """

    model_dir: Path = Path(os.getenv("MODEL_DIR", _default_model_dir()))
    port: int = _int_env("PORT", 8080)
    max_concurrency: int = _int_env("MAX_CONCURRENCY", _cpu_count())
    queue_timeout: float = _float_env("QUEUE_TIMEOUT", 30.0)
    max_text_len: int = _int_env("MAX_TEXT_LEN", 5000)
    ort_threads: int = _int_env("ORT_THREADS", _cpu_count())
    model_file: str = os.getenv("MODEL_FILE", "kokoro-v1.1-zh.onnx")
    voices_file: str = os.getenv("VOICES_FILE", "voices-v1.1-zh.bin")
    vocab_config_file: str = os.getenv("VOCAB_CONFIG_FILE", "config.json")
    default_voice: str = os.getenv("DEFAULT_VOICE", "zf_001")
    max_segment_chars: int = _int_env("MAX_SEGMENT_CHARS", 120)
    silence_ms_between_segments: int = _int_env("SILENCE_MS_BETWEEN_SEGMENTS", 120)
    default_speed: float = _float_env("DEFAULT_SPEED", 1.0)
    sample_rate: int = _int_env("SAMPLE_RATE", 24000)

    @property
    def model_path(self) -> Path:
        return self.model_dir / self.model_file

    @property
    def voices_path(self) -> Path:
        return self.model_dir / self.voices_file

    @property
    def vocab_config_path(self) -> Path:
        return self.model_dir / self.vocab_config_file


settings = Settings()


def apply_thread_env(config: Settings = settings) -> None:
    """设置 CPU 推理线程相关环境变量。

    ``kokoro-onnx`` 当前没有暴露 ONNX Runtime SessionOptions，因此用 ORT/OMP
    环境变量约束线程数。该函数需要在模型加载前调用；重复调用不会造成副作用。
    """

    thread_count = str(config.ort_threads)
    os.environ.setdefault("OMP_NUM_THREADS", thread_count)
    os.environ.setdefault("ORT_NUM_THREADS", thread_count)
    os.environ.setdefault("ONNX_NUM_THREADS", thread_count)


apply_thread_env()
