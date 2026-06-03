#!/usr/bin/env bash
set -euo pipefail

# 构建阶段需要真实模型资产才能做到运行时零网络依赖。
# 该脚本默认下载到项目 models/ 目录；大文件由 .gitignore/.dockerignore 控制，不入库。

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_DIR="${MODEL_DIR:-${ROOT_DIR}/models}"
BASE_URL="${KOKORO_ONNX_BASE_URL:-https://huggingface.co/xun/kokoro-v1.1-zh-onnx/resolve/main/onnx}"

mkdir -p "${MODEL_DIR}"

download() {
  local name="$1"
  local expected_sha="$2"
  local url="${BASE_URL}/${name}"
  local target="${MODEL_DIR}/${name}"

  if [[ -s "${target}" ]]; then
    echo "${name} 已存在，校验后复用。"
  else
    echo "下载 ${name} ..."
    curl -L --fail --retry 3 --retry-delay 2 -o "${target}.tmp" "${url}"
    mv "${target}.tmp" "${target}"
  fi

  verify_sha256 "${target}" "${expected_sha}"
}

verify_sha256() {
  local target="$1"
  local expected_sha="$2"
  local actual_sha

  if command -v sha256sum >/dev/null 2>&1; then
    actual_sha="$(sha256sum "${target}" | awk '{print $1}')"
  else
    actual_sha="$(shasum -a 256 "${target}" | awk '{print $1}')"
  fi

  if [[ "${actual_sha}" != "${expected_sha}" ]]; then
    echo "校验失败: ${target}" >&2
    echo "期望: ${expected_sha}" >&2
    echo "实际: ${actual_sha}" >&2
    exit 1
  fi
}

download "kokoro-v1.1-zh.onnx" "eefec708cbc7aba8e8129b5c2f7cb92e1fe7d281af1e1dd451592d9ff0714a0d"
download "voices-v1.1-zh.bin" "14cb6186c99e4f6016871405f62046c5df863ae27465cbdc4ee08be7dd703acd"
download "config.json" "bc333efa5ce4ceff433c8c8e5d027a1eca0166001e4e4a62bea2d26ff7a46890"

echo "模型资产已准备在 ${MODEL_DIR}"
