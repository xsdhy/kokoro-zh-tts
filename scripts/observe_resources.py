#!/usr/bin/env python3
"""阶段 5 资源占用观察脚本。

脚本会加载模型、执行一次短文本合成，并打印进程常驻内存与耗时。这里尽量只使用
Python 标准库，避免为观察脚本额外增加运行依赖。
"""

from __future__ import annotations

import resource
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings
from backend.app.tts_engine import engine


def memory_mb() -> float:
    """返回当前进程最大常驻内存，兼容 macOS 与 Linux 单位差异。"""

    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return usage / 1024 / 1024
    return usage / 1024


def main() -> None:
    """观察模型加载和一次合成后的资源占用。"""

    start = time.perf_counter()
    engine.load()
    load_seconds = time.perf_counter() - start
    after_load_mb = memory_mb()

    synth_start = time.perf_counter()
    result = engine.synthesize("资源占用观察测试。", voice=settings.default_voice, speed=1.0)
    synth_seconds = time.perf_counter() - synth_start
    after_synth_mb = memory_mb()

    print(f"模型加载耗时: {load_seconds:.2f}s")
    print(f"短句合成耗时: {synth_seconds:.2f}s")
    print(f"音频时长: {len(result.samples) / result.sample_rate:.2f}s")
    print(f"加载后最大常驻内存: {after_load_mb:.1f} MB")
    print(f"合成后最大常驻内存: {after_synth_mb:.1f} MB")


if __name__ == "__main__":
    main()
