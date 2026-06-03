"""推理并发控制。

Kokoro/ONNX 推理是 CPU 密集型任务，过多请求同时进入会让延迟急剧上升。本模块
用信号量限制同时推理数，并用等待超时作为过载保护。
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

from .config import settings


class QueueTimeoutError(RuntimeError):
    """等待推理槽位超时。"""


@dataclass
class InferenceGate:
    """推理闸门。

    ``asyncio.Semaphore`` 只保护进入推理区的请求；真正的同步推理会交给线程池执行，
    避免阻塞 FastAPI 的事件循环。
    """

    max_concurrency: int = settings.max_concurrency
    queue_timeout: float = settings.queue_timeout

    def __post_init__(self) -> None:
        self._semaphore = asyncio.Semaphore(self.max_concurrency)

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        """等待并占用一个推理槽位；超时则抛出业务异常。"""

        try:
            await asyncio.wait_for(self._semaphore.acquire(), timeout=self.queue_timeout)
        except TimeoutError as exc:
            raise QueueTimeoutError("服务繁忙，请稍后重试") from exc

        try:
            yield
        finally:
            self._semaphore.release()


inference_gate = InferenceGate()
