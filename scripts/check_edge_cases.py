#!/usr/bin/env python3
"""阶段 5 边界用例检查脚本。

这个脚本直接调用函数级 TTS 引擎，避免依赖 API 服务是否正在运行。它覆盖需求中
列出的关键输入类型：超长文本、纯英文、中英混排、特殊符号、空输入。
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    # 允许用户从任意目录直接执行脚本。
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings
from backend.app.tts_engine import engine


def expect_success(name: str, text: str) -> None:
    """期望合成成功，并打印音频基础信息。"""

    result = engine.synthesize(text, voice=settings.default_voice, speed=1.0)
    duration = len(result.samples) / result.sample_rate
    print(f"[通过] {name}: {duration:.2f}s, {len(result.samples)} samples")


def expect_failure(name: str, text: str) -> None:
    """期望输入被拒绝；如果合成成功则说明校验出现漏洞。"""

    try:
        engine.synthesize(text, voice=settings.default_voice, speed=1.0)
    except ValueError as exc:
        print(f"[通过] {name}: {exc}")
        return
    raise AssertionError(f"{name} 应该失败，但实际合成成功")


def main() -> None:
    """执行所有边界用例。"""

    expect_success("超长文本", "这是超长文本切分测试。" * 80)
    expect_success("纯英文", "Hello, this is a local Kokoro text to speech test.")
    expect_success("中英混排", "你好，Kokoro TTS 可以在 CPU 上处理 English 和中文。")
    expect_success("特殊符号", "特殊符号测试：￥100、50%、A/B、（括号）和省略号……")
    expect_failure("空输入", "   ")


if __name__ == "__main__":
    main()
