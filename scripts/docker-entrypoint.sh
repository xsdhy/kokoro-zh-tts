#!/usr/bin/env bash
set -euo pipefail

# 容器入口脚本。
#
# 设计目标：既保留“开箱即用”（镜像已内置模型，零网络依赖即可启动），
# 又支持把模型目录挂载到宿主机卷。当挂载的目录为空（模型缺失）时，自动
# 下载一次到该目录并持久化，后续重启/重建容器直接复用，无需重复下载。

MODEL_DIR="${MODEL_DIR:-/app/models}"
MODEL_FILE="${MODEL_FILE:-kokoro-v1.1-zh.onnx}"
VOICES_FILE="${VOICES_FILE:-voices-v1.1-zh.bin}"
VOCAB_CONFIG_FILE="${VOCAB_CONFIG_FILE:-config.json}"
# 模型缺失时是否自动下载，默认开启；设为 0 可关闭（缺失时 /health 报告 degraded）。
MODELS_AUTO_DOWNLOAD="${MODELS_AUTO_DOWNLOAD:-1}"

models_present() {
  [[ -s "${MODEL_DIR}/${MODEL_FILE}" \
    && -s "${MODEL_DIR}/${VOICES_FILE}" \
    && -s "${MODEL_DIR}/${VOCAB_CONFIG_FILE}" ]]
}

if models_present; then
  echo "[entrypoint] 模型已就绪：${MODEL_DIR}"
elif [[ "${MODELS_AUTO_DOWNLOAD}" == "1" ]]; then
  echo "[entrypoint] 模型缺失，开始自动下载到 ${MODEL_DIR} ..."
  MODEL_DIR="${MODEL_DIR}" bash /app/scripts/fetch_models.sh
else
  echo "[entrypoint] 警告：模型缺失且已禁用自动下载，/health 将报告 model_loaded=false。" >&2
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}"
