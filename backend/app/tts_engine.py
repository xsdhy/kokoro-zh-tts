"""中文 TTS 核心引擎。

本模块只关心“文本 -> 音频样本 / WAV 字节”的函数级能力：
- 启动后按需加载一次 ZHG2P 和 Kokoro ONNX 实例；
- 将长文本切分为多个较短片段，降低超过模型上下文窗口的风险；
- 分段合成后拼接为一段完整的 24kHz 单声道音频。
"""

from __future__ import annotations

import io
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import soundfile as sf

from .config import Settings, settings
from .voices import default_voice, voice_ids


class TTSEngineError(RuntimeError):
    """TTS 引擎内部错误。"""


class ModelAssetError(TTSEngineError):
    """模型资产缺失或不可读。"""


class SynthesisError(TTSEngineError):
    """单次合成失败。"""


@dataclass(frozen=True)
class SynthesisResult:
    """函数级合成结果。"""

    samples: np.ndarray
    sample_rate: int


class KokoroZhTTSEngine:
    """Kokoro 中文 TTS 引擎封装。

    ``kokoro-onnx`` 和 ``misaki`` 的初始化都比较重，因此本类用懒加载 + 锁保证
    一个进程内只构造一次真实模型对象。FastAPI 阶段可以在 startup 里显式调用
    ``load()`` 预热，也可以等首个请求触发加载。
    """

    _sentence_break_re = re.compile(r"([。！？!?；;：:\n]+)")
    _soft_break_re = re.compile(r"([，,、\s]+)")

    def __init__(self, config: Settings = settings) -> None:
        self.config = config
        self._lock = threading.Lock()
        self._loaded = False
        self._g2p = None
        self._kokoro = None

    @property
    def is_loaded(self) -> bool:
        """返回模型是否已经加载完成。"""

        return self._loaded

    def load(self) -> None:
        """加载 G2P 与 Kokoro ONNX 模型。

        这里做双重检查，避免并发首个请求同时初始化两份模型，占用额外内存。
        """

        if self._loaded:
            return

        with self._lock:
            if self._loaded:
                return

            self._ensure_assets_exist()

            # 延迟导入让单元测试/静态检查不必安装完整推理依赖。
            from kokoro_onnx import Kokoro
            from misaki.espeak import EspeakG2P
            from misaki import zh

            # 中文 G2P 遇到英文片段时调用 espeak-ng 回退，避免中英混排里的
            # English 被直接移除。这里不用 misaki[en]，因为它会拉入较重的
            # spaCy/transformer 依赖，不符合本项目的小镜像目标。
            english_g2p = EspeakG2P("en-us", version="1.1")

            def english_callable(text: str) -> str:
                """把 EspeakG2P 的二元组返回值适配成 ZHG2P 需要的字符串。"""

                phonemes, _ = english_g2p(text)
                return phonemes

            self._g2p = zh.ZHG2P(version="1.1", en_callable=english_callable)
            self._kokoro = Kokoro(
                str(self.config.model_path),
                str(self.config.voices_path),
                vocab_config=str(self.config.vocab_config_path),
            )
            self._loaded = True

    def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        speed: float | None = None,
    ) -> SynthesisResult:
        """把文本合成为完整音频样本。

        Args:
            text: 待合成文本，允许中英混排。
            voice: Kokoro 音色 id，缺省使用中文默认音色。
            speed: 语速，缺省为配置默认值。

        Returns:
            ``SynthesisResult``，包含 float32 samples 和采样率。
        """

        normalized_text = self._normalize_text(text)
        if not normalized_text:
            raise ValueError("文本不能为空")

        selected_voice = voice or self.config.default_voice or default_voice()
        if selected_voice not in voice_ids():
            raise ValueError(f"未知音色: {selected_voice}")

        selected_speed = self._validate_speed(speed if speed is not None else self.config.default_speed)
        segments = split_text(normalized_text, max_chars=self.config.max_segment_chars)
        if not segments:
            raise ValueError("文本不能为空")

        self.load()

        pieces: list[np.ndarray] = []
        sample_rate = self.config.sample_rate
        for index, segment in enumerate(segments):
            try:
                samples, actual_sample_rate = self._synthesize_segment(
                    segment,
                    voice=selected_voice,
                    # Kokoro v1.1 中文模型的原生 speed 存在小数截断/低速溢出问题。
                    # 这里统一用 1.0 合成，再在下方用 numpy 做轻量重采样变速。
                    speed=1.0,
                )
            except Exception as exc:  # noqa: BLE001 - 需要把底层异常包装成业务错误
                raise SynthesisError(f"第 {index + 1} 个文本分段合成失败: {segment[:30]}") from exc

            sample_rate = int(actual_sample_rate)
            pieces.append(_change_speed(_to_mono_float32(samples), selected_speed))
            if index < len(segments) - 1:
                pieces.append(_silence(sample_rate, self.config.silence_ms_between_segments))

        if not pieces:
            raise SynthesisError("未生成任何音频片段")

        return SynthesisResult(samples=np.concatenate(pieces), sample_rate=sample_rate)

    def synthesize_wav_bytes(
        self,
        text: str,
        *,
        voice: str | None = None,
        speed: float | None = None,
    ) -> bytes:
        """合成并编码为 WAV 字节，供 API 直接返回。"""

        result = self.synthesize(text, voice=voice, speed=speed)
        return encode_wav(result.samples, result.sample_rate)

    def _ensure_assets_exist(self) -> None:
        """检查模型文件是否存在，给出明确的修复提示。"""

        missing = [
            path
            for path in (
                self.config.model_path,
                self.config.voices_path,
                self.config.vocab_config_path,
            )
            if not path.exists()
        ]
        if missing:
            joined = ", ".join(str(path) for path in missing)
            raise ModelAssetError(f"模型资产缺失: {joined}。请先运行 models/fetch_models.sh。")

    def _synthesize_segment(self, text: str, *, voice: str, speed: float) -> tuple[np.ndarray, int]:
        """合成单个文本分段。"""

        if self._g2p is None or self._kokoro is None:
            raise TTSEngineError("模型尚未加载")

        phonemes, _ = self._g2p(text)
        return self._kokoro.create(phonemes, voice=voice, speed=speed, is_phonemes=True)

    @staticmethod
    def _normalize_text(text: str) -> str:
        """做最小文本归一化，保留原始语义和标点。"""

        return re.sub(r"\s+", " ", text or "").strip()

    @staticmethod
    def _validate_speed(speed: float) -> float:
        """校验语速范围。"""

        value = float(speed)
        if value < 0.5 or value > 2.0:
            raise ValueError("speed 必须在 0.5 到 2.0 之间")
        return value


def split_text(text: str, *, max_chars: int = 120) -> list[str]:
    """按中文标点和长度阈值切分文本。

    策略分三层：
    1. 优先保留句末标点，按句子切；
    2. 单句过长时再按逗号、顿号、空白等软断点切；
    3. 仍然过长的片段按固定长度硬切，确保单段不超过阈值。
    """

    normalized = re.sub(r"\s+", " ", text or "").strip()
    if not normalized:
        return []

    sentence_chunks = _split_keep_delimiter(normalized, KokoroZhTTSEngine._sentence_break_re)
    segments: list[str] = []
    for chunk in sentence_chunks:
        if len(chunk) <= max_chars:
            segments.append(chunk)
            continue

        for soft_chunk in _split_keep_delimiter(chunk, KokoroZhTTSEngine._soft_break_re):
            if len(soft_chunk) <= max_chars:
                segments.append(soft_chunk)
            else:
                segments.extend(_hard_wrap(soft_chunk, max_chars=max_chars))

    return _merge_short_segments(segments, max_chars=max_chars)


def encode_wav(samples: np.ndarray, sample_rate: int) -> bytes:
    """把 float32 音频样本编码为 WAV。"""

    buffer = io.BytesIO()
    sf.write(buffer, _to_mono_float32(samples), sample_rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def write_wav(path: str | Path, samples: np.ndarray, sample_rate: int) -> None:
    """写出 WAV 文件；阶段 0 验证脚本会调用它。"""

    sf.write(str(path), _to_mono_float32(samples), sample_rate, format="WAV", subtype="PCM_16")


def _split_keep_delimiter(text: str, pattern: re.Pattern[str]) -> list[str]:
    """按正则切分并把分隔符拼回前一个片段，避免朗读时丢失停顿信息。"""

    parts = pattern.split(text)
    chunks: list[str] = []
    current = ""
    for part in parts:
        if not part:
            continue
        current += part
        if pattern.fullmatch(part):
            chunks.append(current.strip())
            current = ""
    if current.strip():
        chunks.append(current.strip())
    return chunks


def _hard_wrap(text: str, *, max_chars: int) -> list[str]:
    """没有合适标点时按固定长度切分。"""

    return [text[index : index + max_chars].strip() for index in range(0, len(text), max_chars) if text[index : index + max_chars].strip()]


def _merge_short_segments(segments: Iterable[str], *, max_chars: int) -> list[str]:
    """合并过短片段，减少推理次数，同时保持长度上限。"""

    merged: list[str] = []
    current = ""
    for segment in (item.strip() for item in segments if item.strip()):
        candidate = f"{current}{segment}" if current else segment
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                merged.append(current)
            current = segment
    if current:
        merged.append(current)
    return merged


def _to_mono_float32(samples: np.ndarray) -> np.ndarray:
    """统一音频数组格式，避免拼接时 dtype/shape 不一致。"""

    array = np.asarray(samples, dtype=np.float32)
    if array.ndim == 2:
        array = array.mean(axis=1)
    return np.ascontiguousarray(array)


def _silence(sample_rate: int, duration_ms: int) -> np.ndarray:
    """生成分段间短静音，让长文本拼接听起来更自然。"""

    length = max(0, int(sample_rate * duration_ms / 1000))
    return np.zeros(length, dtype=np.float32)


def _change_speed(samples: np.ndarray, speed: float) -> np.ndarray:
    """用线性插值做后处理变速。

    ``speed`` 大于 1 会缩短音频，小于 1 会拉长音频。线性插值音质不如专业 DSP，
    但对当前阶段的语速滑块足够稳定，并且不增加 ffmpeg/scipy 等额外依赖。
    """

    if abs(speed - 1.0) < 1e-6:
        return samples

    source = _to_mono_float32(samples)
    target_length = max(1, int(round(len(source) / speed)))
    if len(source) <= 1 or target_length == len(source):
        return source

    source_positions = np.arange(len(source), dtype=np.float32)
    target_positions = np.linspace(0, len(source) - 1, num=target_length, dtype=np.float32)
    return np.interp(target_positions, source_positions, source).astype(np.float32)


engine = KokoroZhTTSEngine()
