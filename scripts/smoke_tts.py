#!/usr/bin/env python3
"""阶段 0 可行性验证脚本。

运行示例：
    python scripts/smoke_tts.py --text "你好，欢迎使用本地语音合成服务。"

脚本会执行完整链路：text -> ZHG2P -> Kokoro ONNX -> audio.wav。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    # 允许用户直接执行 scripts/smoke_tts.py，而不必手动设置 PYTHONPATH。
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.tts_engine import engine, write_wav


def main() -> None:
    parser = argparse.ArgumentParser(description="生成一段中文 WAV，用于验证 Kokoro 中文 TTS 可行性。")
    parser.add_argument("--text", default="你好，欢迎使用本地语音合成服务。", help="待合成文本")
    parser.add_argument("--voice", default=None, help="音色 id，例如 zf_001")
    parser.add_argument("--speed", type=float, default=1.0, help="语速，范围 0.5-2.0")
    parser.add_argument("--output", default="audio.wav", help="输出 WAV 文件路径")
    args = parser.parse_args()

    result = engine.synthesize(args.text, voice=args.voice, speed=args.speed)
    output = Path(args.output)
    write_wav(output, result.samples, result.sample_rate)
    print(f"已生成 {output.resolve()}，采样率 {result.sample_rate} Hz，样本数 {len(result.samples)}。")


if __name__ == "__main__":
    main()
