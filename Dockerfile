# ---- 阶段 1：构建前端静态文件 ----
FROM node:20-slim AS frontend

WORKDIR /fe

# 先复制依赖清单，利用 Docker layer cache 加速重复构建。
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build


# ---- 阶段 2：下载并校验模型资产 ----
FROM python:3.11-slim AS assets

WORKDIR /workspace

# curl 仅在资产阶段使用，不进入最终运行时镜像。
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY scripts/fetch_models.sh ./scripts/fetch_models.sh
RUN MODEL_DIR=/workspace/models bash ./scripts/fetch_models.sh


# ---- 阶段 3：运行时镜像 ----
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    MODEL_DIR=/app/models \
    MODELS_AUTO_DOWNLOAD=1

WORKDIR /app

# 运行时只保留必要系统依赖：
# - espeak-ng：供中英混排时的英文音素回退使用；
# - libsndfile1：soundfile 写 WAV 时需要的系统库；
# - curl：容器 HEALTHCHECK 使用。
RUN apt-get update \
    && apt-get install -y --no-install-recommends espeak-ng libsndfile1 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import jieba; jieba.initialize()"

COPY backend/app ./app
COPY scripts ./scripts
# 镜像内置模型：默认零网络依赖即可启动；挂载卷可覆盖该目录。
COPY --from=assets /workspace/models ./models
COPY --from=frontend /fe/dist ./static
RUN chmod +x ./scripts/*.sh

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1

# 入口脚本：模型缺失（例如挂载了空目录）时自动下载一次，然后启动服务。
ENTRYPOINT ["./scripts/docker-entrypoint.sh"]
